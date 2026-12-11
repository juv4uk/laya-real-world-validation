program LayaTui;

{$mode objfpc}{$H+}
{$codepage utf8}

uses
  {$IFDEF UNIX}fpwidestring,{$ENDIF}
  {$IFDEF MSWINDOWS}Windows,{$ENDIF}
  Objects, UDrivers, UViews, UMenus, UDialogs, UApp,
  Classes, SysUtils, fphttpclient, fpjson, jsonparser;

const
  DEFAULT_API_URL = 'http://127.0.0.1:8765';

  cmLayaRefresh = 1101;
  cmLayaLoad = 1102;
  cmLayaUnload = 1103;
  cmLayaAsk = 1104;
  cmLayaAbout = 1105;
  cmLayaSelect = 1106;
  cmLayaCopy = 1107;
  cmLayaSchema = 1108;
  cmLayaJson = 1109;
  cmLayaDiag = 1110;

type
  TLayaApp = object(TApplication)
    FProfiles: TStringList;
    FLoaded: TStringList;
    FProfileList: PListBox;
    FInfoView: PStaticText;
    FPromptList: PListBox;
    FResultList: PListBox;
    FPromptWrapWidth: Integer;
    FResultWrapWidth: Integer;
    FMainWindow: PWindow;
    FLastStatus: UnicodeString;
    FLastQuery: UnicodeString;
    FResultText: UnicodeString;
    FSelectedProfile: UnicodeString;
    FDefaultProfile: UnicodeString;
    FStartupLoadError: UnicodeString;
    FDevice: UnicodeString;
    FOnline: Boolean;
    // Решта полів /health, які раніше викидалися.
    FMaxLoaded: Integer;
    FAutoLoadDefault: Boolean;
    FRegisteredCount: Integer;
    FProfileLoadError: UnicodeString;
    // Останній прогноз: деталі для звірки.
    FLastAnswerProfile: UnicodeString;
    FLastAnswerMillis: Integer;
    FLastAnswerBytes: Integer;
    FLastAnswerJson: UnicodeString;
    FSchemaText: UnicodeString;
    FLastAnswerSummary: UnicodeString;
    // Метадані профілів із /health -> profile_details.
    FProfileRoles: TStringList;
    FProfileDescriptions: TStringList;
    FProfileSources: TStringList;
    FAutoTaskDetection: Boolean;
    constructor Init;
    destructor Done; virtual;
    procedure InitMenuBar; virtual;
    procedure InitStatusLine; virtual;
    procedure HandleEvent(var Event: TEvent); virtual;
    procedure BuildWorkspace;
    procedure RefreshBackend;
    procedure RebuildProfileList;
    procedure SelectProfile;
    procedure UpdateInfo;
    procedure UpdateQueryView;
    procedure UpdateResultView;
    procedure CopyAnswer;
    function SelectedProfile: UnicodeString;
    procedure LoadSelectedProfile;
    procedure UnloadSelectedProfile;
    procedure AskModel;
    procedure ShowAbout;
    procedure ShowSchema;
    procedure ShowLastJson;
    procedure ShowDiagnostics;
  end;

var
  ApiUrl: string;
  MyApp: TLayaApp;

function FindData(Parent: TJSONData; const Key: string): TJSONData;
begin
  Result := nil;
  if Parent = nil then
    Exit;
  if Parent.JSONType = jtObject then
    Result := TJSONObject(Parent).Find(Key);
end;

function JsonText(Parent: TJSONData; const Key: string;
  const DefaultValue: UnicodeString): UnicodeString;
var
  Value: TJSONData;
begin
  Value := FindData(Parent, Key);
  if Value = nil then
    Exit(DefaultValue);
  if Value.JSONType = jtNull then
    Exit(DefaultValue);
  Result := UnicodeString(Value.AsString);
end;

function JsonNumber(Parent: TJSONData; const Key: string;
  DefaultValue: Double): Double;
var
  Value: TJSONData;
begin
  Value := FindData(Parent, Key);
  if Value = nil then
    Exit(DefaultValue);
  if Value.JSONType <> jtNumber then
    Exit(DefaultValue);
  Result := Value.AsFloat;
end;

function JsonInt(Parent: TJSONData; const Key: string;
  DefaultValue: Integer): Integer;
begin
  Result := Trunc(JsonNumber(Parent, Key, DefaultValue));
end;

{ Булеве поле. У JSON воно має тип jtBoolean, але деякі бекенди віддають
  0/1 числом або "true" рядком — приймаємо обидві форми, щоб панель не
  показувала «ні» там, де насправді «так». }
function JsonBool(Parent: TJSONData; const Key: string;
  DefaultValue: Boolean): Boolean;
var
  Value: TJSONData;
  Text: string;
begin
  Value := FindData(Parent, Key);
  if Value = nil then
    Exit(DefaultValue);
  case Value.JSONType of
    jtBoolean:
      Result := Value.AsBoolean;
    jtNumber:
      Result := Value.AsFloat <> 0;
    jtString:
      begin
        Text := LowerCase(Trim(Value.AsString));
        Result := (Text = 'true') or (Text = '1') or (Text = 'yes');
      end;
  else
    Result := DefaultValue;
  end;
end;

{ Лічильники запитів. Глобальні, бо HttpGet — вільна функція, а стан
  діагностики потрібен поза об'єктом. }
var
  HttpRequestCount: Integer = 0;
  HttpFailureCount: Integer = 0;
  HttpLastMillis: Integer = 0;
  HttpLastPath: string = '';
  ServerVersion: string = '';

{ Запам'ятовує версію бекенду з заголовка Server. }
procedure RememberServerVersion(Client: TFPHTTPClient);
var
  Line: string;
begin
  if ServerVersion <> '' then
    Exit;
  for Line in Client.ResponseHeaders do
    if Pos('server:', LowerCase(Line)) = 1 then
    begin
      ServerVersion := Trim(Copy(Line, 8, MaxInt));
      Exit;
    end;
end;

function HttpGet(const Path: string): UTF8String;
var
  Client: TFPHTTPClient;
  Started: TDateTime;
begin
  Client := TFPHTTPClient.Create(nil);
  try
    Client.ConnectTimeout := 5000;
    Client.IOTimeout := 5000; // Health and schema requests must not freeze the UI for 30 minutes.
    Client.AddHeader('Accept', 'application/json');
    Started := Now;
    try
      Result := UTF8String(Client.Get(ApiUrl + Path));
      Inc(HttpRequestCount);
      HttpLastMillis := Round((Now - Started) * 24 * 60 * 60 * 1000);
      HttpLastPath := Path;
      RememberServerVersion(Client);
    except
      Inc(HttpRequestCount);
      Inc(HttpFailureCount);
      raise;
    end;
  finally
    Client.Free;
  end;
end;

function HttpPost(const Path: string; const Body: UTF8String): UTF8String;
var
  Client: TFPHTTPClient;
  BodyStream: TStringStream;
begin
  Client := TFPHTTPClient.Create(nil);
  BodyStream := TStringStream.Create('');
  try
    if Length(Body) > 0 then
      BodyStream.WriteBuffer(Body[1], Length(Body));
    BodyStream.Position := 0;
    Client.ConnectTimeout := 5000;
    Client.IOTimeout := 1800000;
    Client.AddHeader('Accept', 'application/json');
    Client.AddHeader('Content-Type', 'application/json; charset=utf-8');
    Client.RequestBody := BodyStream;
    Result := UTF8String(Client.Post(ApiUrl + Path));
  finally
    Client.RequestBody := nil;
    BodyStream.Free;
    Client.Free;
  end;
end;

function ParseJson(const Raw: UTF8String): TJSONData;
begin
  Result := GetJSON(Raw);
end;

function ContainsName(List: TStrings; const Value: UnicodeString): Boolean;
begin
  Result := List.IndexOf(UTF8Encode(Value)) >= 0;
end;

function ProbabilitySummary(Answer: TJSONData): UnicodeString;
var
  Probabilities, Item: TJSONData;
  Names: array of UnicodeString;
  Values: array of Double;
  Used: array of Boolean;
  I, J, BestIndex, Count: Integer;
  BestValue: Double;
  Part: UnicodeString;
begin
  Result := '';
  Probabilities := FindData(Answer, 'probabilities');
  if Probabilities = nil then
    Exit;
  if Probabilities.JSONType <> jtObject then
    Exit;

  Count := TJSONObject(Probabilities).Count;
  SetLength(Names, Count);
  SetLength(Values, Count);
  SetLength(Used, Count);
  for I := 0 to Count - 1 do
  begin
    Names[I] := UnicodeString(TJSONObject(Probabilities).Names[I]);
    Item := TJSONObject(Probabilities).Items[I];
    if (Item <> nil) and (Item.JSONType = jtNumber) then
      Values[I] := Item.AsFloat
    else
      Values[I] := -1;
    Used[I] := False;
  end;

  for J := 0 to 2 do
  begin
    BestIndex := -1;
    BestValue := -1;
    for I := 0 to Count - 1 do
      if (not Used[I]) and (Values[I] > BestValue) then
      begin
        BestValue := Values[I];
        BestIndex := I;
      end;
    if BestIndex < 0 then
      Break;
    Used[BestIndex] := True;
    Part := Names[BestIndex] + ' ' + UnicodeString(FormatFloat('0.0%', BestValue));
    if Result = '' then
      Result := Part
    else
      Result := Result + '; ' + Part;
  end;
end;

function TaskSummary(const Title: UnicodeString; Answer: TJSONData): UnicodeString;
var
  Choice: UnicodeString;
  Confidence: Double;
  ProbabilityText: UnicodeString;
begin
  if Answer = nil then
    Exit(Title + ': відповідь відсутня');
  if Answer.JSONType <> jtObject then
    Exit(Title + ': відповідь має неочікуваний формат');

  Choice := JsonText(Answer, 'choice', 'невідомо');
  Confidence := JsonNumber(Answer, 'answer_confidence', -1);
  Result := Title + ': ' + Choice;
  if Confidence >= 0 then
    Result := Result + '  (' + UnicodeString(FormatFloat('0.0%', Confidence)) + ')';

  ProbabilityText := ProbabilitySummary(Answer);
  if ProbabilityText <> '' then
    Result := Result + #13#10 + '  Найімовірніші: ' + ProbabilityText;
end;

procedure AppendWrappedLine(Items: PUnicodeStringCollection;
  var ItemCount: Integer; const Value: UnicodeString; MaxWidth: Integer);
var
  Remaining, Line: UnicodeString;
  BreakAt: Integer;
begin
  Remaining := Value;
  if MaxWidth < 1 then
    MaxWidth := 1;

  if Remaining = '' then
  begin
    Items^.AtInsert(ItemCount, '');
    Inc(ItemCount);
    Exit;
  end;

  while Length(Remaining) > MaxWidth do
  begin
    BreakAt := MaxWidth;
    while (BreakAt > 1) and (Remaining[BreakAt] <> ' ') do
      Dec(BreakAt);
    if BreakAt <= 1 then
      BreakAt := MaxWidth;

    Line := Copy(Remaining, 1, BreakAt);
    while (Length(Line) > 0) and (Line[Length(Line)] = ' ') do
      Delete(Line, Length(Line), 1);

    Items^.AtInsert(ItemCount, Line);
    Inc(ItemCount);

    Delete(Remaining, 1, BreakAt);
    while (Length(Remaining) > 0) and (Remaining[1] = ' ') do
      Delete(Remaining, 1, 1);
  end;

  Items^.AtInsert(ItemCount, Remaining);
  Inc(ItemCount);
end;

{$IFDEF MSWINDOWS}
function CopyUnicodeToClipboard(const Value: UnicodeString): Boolean;
var
  MemoryHandle: HGLOBAL;
  MemoryPointer: Pointer;
  ByteCount: PtrUInt;
begin
  Result := False;
  if Value = '' then
    Exit;

  ByteCount := (Length(Value) + 1) * SizeOf(WideChar);
  MemoryHandle := GlobalAlloc(GMEM_MOVEABLE, ByteCount);
  if MemoryHandle = 0 then
    Exit;

  MemoryPointer := GlobalLock(MemoryHandle);
  if MemoryPointer = nil then
  begin
    GlobalFree(MemoryHandle);
    Exit;
  end;

  Move(PWideChar(Value)^, MemoryPointer^, ByteCount);
  GlobalUnlock(MemoryHandle);

  if not OpenClipboard(0) then
  begin
    GlobalFree(MemoryHandle);
    Exit;
  end;

  try
    if not EmptyClipboard then
      Exit;
    if SetClipboardData(CF_UNICODETEXT, MemoryHandle) <> 0 then
    begin
      // The system owns the movable memory after SetClipboardData succeeds.
      MemoryHandle := 0;
      Result := True;
    end;
  finally
    CloseClipboard;
    if MemoryHandle <> 0 then
      GlobalFree(MemoryHandle);
  end;
end;
{$ENDIF}

constructor TLayaApp.Init;
begin
  // Free Vision's inherited TObject.Init clears object data fields.
  // Initialize TLayaApp-owned fields only after the inherited constructor.
  inherited Init;
  FProfiles := TStringList.Create;
  FLoaded := TStringList.Create;
  FProfileList := nil;
  FInfoView := nil;
  FPromptList := nil;
  FResultList := nil;
  FPromptWrapWidth := 70;
  FResultWrapWidth := 70;
  FMainWindow := nil;
  FLastStatus := 'Початкове підключення до локального backend...';
  FLastQuery := '';
  FResultText := '';
  FSelectedProfile := '';
  FDefaultProfile := '';
  FStartupLoadError := '';
  FDevice := '—';
  FOnline := False;
  FMaxLoaded := 0;
  FAutoLoadDefault := False;
  FRegisteredCount := 0;
  FProfileLoadError := '';
  FLastAnswerProfile := '';
  FLastAnswerMillis := 0;
  FLastAnswerBytes := 0;
  FLastAnswerJson := '';
  FSchemaText := '';
  FLastAnswerSummary := '';
  FProfileRoles := TStringList.Create;
  FProfileDescriptions := TStringList.Create;
  FProfileSources := TStringList.Create;
  FAutoTaskDetection := False;
  BuildWorkspace;
  RefreshBackend;
end;

destructor TLayaApp.Done;
begin
  inherited Done;
  FLoaded.Free;
  FProfiles.Free;
  FProfileRoles.Free;
  FProfileDescriptions.Free;
  FProfileSources.Free;
end;

procedure TLayaApp.InitMenuBar;
var
  R: Objects.TRect;
  Items: PMenuItem;
begin
  GetExtent(R);
  R.B.Y := R.A.Y + 1;

  // The brand menu is the leftmost item, like the Apple menu in macOS.
  // Keep the mark ASCII-only so it remains readable in Windows Terminal.
  Items := NewSubMenu('o-o ~V~yshnia', hcNoContext,
    NewMenu(
      NewItem('~П~ро Vyshnia Terminal', '', kbNoKey, cmLayaAbout, hcNoContext,
      NewItem('~В~ихід', '', kbAltX, cmQuit, hcNoContext, nil))),
    NewSubMenu('~М~одель', hcNoContext,
      NewMenu(
        NewItem('~О~новити стан', '', kbF2, cmLayaRefresh, hcNoContext,
        NewItem('~В~ибрати модель', '', kbF4, cmLayaSelect, hcNoContext,
        NewItem('~З~авантажити профіль', '', kbF5, cmLayaLoad, hcNoContext,
        NewItem('~Д~іагностика', '', kbNoKey, cmLayaDiag, hcNoContext,
        NewItem('~В~ивантажити профіль', '', kbF6, cmLayaUnload, hcNoContext,
        nil)))))),
      NewSubMenu('~З~апит', hcNoContext,
        NewMenu(
          NewItem('~П~оставити запит', '', kbF3, cmLayaAsk, hcNoContext,
          NewItem('~К~опіювати відповідь', '', kbF7, cmLayaCopy, hcNoContext,
          NewItem('Огляд ~с~хеми', '', kbNoKey, cmLayaSchema, hcNoContext,
          NewItem('~С~ирий JSON прогнозу', '', kbF8, cmLayaJson, hcNoContext,
          nil))))),
        nil)));

  MenuBar := New(PMenuBar, Init(R, NewMenu(Items)));
end;

procedure TLayaApp.InitStatusLine;
var
  R: Objects.TRect;
begin
  GetExtent(R);
  R.A.Y := R.B.Y - 1;
  New(StatusLine, Init(R,
    NewStatusDef(0, $FFFF,
      NewStatusKey('~F2~ Оновити', kbF2, cmLayaRefresh,
      NewStatusKey('~F3~ Запит', kbF3, cmLayaAsk,
      NewStatusKey('~F4~ Модель', kbF4, cmLayaSelect,
      NewStatusKey('~F5~ Завантажити', kbF5, cmLayaLoad,
      NewStatusKey('~F6~ Вивантажити', kbF6, cmLayaUnload,
      NewStatusKey('~F8~ JSON', kbF8, cmLayaJson,
      NewStatusKey('~Alt-X~ Вихід', kbAltX, cmQuit, nil))))))),
      nil)));
end;

procedure TLayaApp.BuildWorkspace;
var
  R, ScreenRect: Objects.TRect;
  ProfileScroll, PromptScroll, ResultScroll: PScrollBar;
  ScreenWidth, ScreenHeight, WindowWidth, WindowHeight: Integer;
  ContentRight, ContentBottom, ButtonTop, ButtonWidth, X: Integer;
begin
  Desktop^.GetExtent(ScreenRect);
  ScreenWidth := ScreenRect.B.X - ScreenRect.A.X;
  ScreenHeight := ScreenRect.B.Y - ScreenRect.A.Y;

  // Use the available terminal area instead of a fixed 79x22 window.
  R.Assign(ScreenRect.A.X + 1, ScreenRect.A.Y + 1,
    ScreenRect.B.X - 1, ScreenRect.B.Y - 3);
  WindowWidth := R.B.X - R.A.X;
  WindowHeight := R.B.Y - R.A.Y;
  ContentRight := WindowWidth - 3;
  ContentBottom := WindowHeight - 1;
  ButtonTop := ContentBottom - 2;

  if (ScreenWidth < 76) or (ScreenHeight < 21) then
  begin
    // The normal Windows console minimum remains a usable fallback.
    R.Assign(1, 1, 79, 22);
    WindowWidth := 78;
    WindowHeight := 21;
    ContentRight := 75;
    ContentBottom := 20;
    ButtonTop := 18;
  end;

  FMainWindow := New(PWindow, Init(R, 'Vyshnia Terminal — Laya', 0));
  if FMainWindow = nil then
    Exit;
  Desktop^.Insert(FMainWindow);

  R.Assign(2, 2, 27, 3);
  FMainWindow^.Insert(New(PStaticText, Init(R, 'ДОСТУПНІ МОДЕЛІ')));

  R.Assign(27, 3, 28, 8);
  ProfileScroll := New(PScrollBar, Init(R));
  R.Assign(2, 3, 27, 8);
  FProfileList := New(PListBox, Init(R, 1, ProfileScroll));
  FMainWindow^.Insert(ProfileScroll);
  FMainWindow^.Insert(FProfileList);

  R.Assign(30, 2, ContentRight, 3);
  FMainWindow^.Insert(New(PStaticText, Init(R, 'СТАН BACKEND')));

  R.Assign(30, 3, ContentRight, 8);
  FInfoView := New(PStaticText, Init(R, 'Backend ще не перевірено.'));
  FMainWindow^.Insert(FInfoView);

  R.Assign(2, 8, ContentRight, 9);
  FMainWindow^.Insert(New(PStaticText, Init(R, 'ОСТАННІЙ ЗАПИТ')));

  R.Assign(ContentRight, 9, ContentRight + 1, 12);
  PromptScroll := New(PScrollBar, Init(R));
  R.Assign(2, 9, ContentRight, 12);
  FPromptList := New(PListBox, Init(R, 1, PromptScroll));
  FMainWindow^.Insert(PromptScroll);
  FMainWindow^.Insert(FPromptList);
  FPromptWrapWidth := ContentRight - 5;

  R.Assign(2, 12, ContentRight, 13);
  FMainWindow^.Insert(New(PStaticText, Init(R,
    'ВІДПОВІДЬ МОДЕЛІ  |  F7 — копіювати  |  PgUp/PgDn — гортати')));

  R.Assign(ContentRight, 13, ContentRight + 1, ButtonTop);
  ResultScroll := New(PScrollBar, Init(R));
  R.Assign(2, 13, ContentRight, ButtonTop);
  FResultList := New(PListBox, Init(R, 1, ResultScroll));
  FMainWindow^.Insert(ResultScroll);
  FMainWindow^.Insert(FResultList);
  FResultWrapWidth := ContentRight - 5;

  ButtonWidth := (ContentRight - 2) div 5;
  X := 2;
  R.Assign(X, ButtonTop, X + ButtonWidth, ContentBottom);
  FMainWindow^.Insert(New(PButton, Init(R, '~В~ибрати', cmLayaSelect, bfNormal)));
  Inc(X, ButtonWidth);
  R.Assign(X, ButtonTop, X + ButtonWidth, ContentBottom);
  FMainWindow^.Insert(New(PButton, Init(R, '~З~авантажити', cmLayaLoad, bfNormal)));
  Inc(X, ButtonWidth);
  R.Assign(X, ButtonTop, X + ButtonWidth, ContentBottom);
  FMainWindow^.Insert(New(PButton, Init(R, '~З~апит', cmLayaAsk, bfNormal)));
  Inc(X, ButtonWidth);
  R.Assign(X, ButtonTop, X + ButtonWidth, ContentBottom);
  FMainWindow^.Insert(New(PButton, Init(R, '~К~опіювати', cmLayaCopy, bfNormal)));
  Inc(X, ButtonWidth);
  R.Assign(X, ButtonTop, ContentRight, ContentBottom);
  FMainWindow^.Insert(New(PButton, Init(R, '~О~новити', cmLayaRefresh, bfNormal)));

  UpdateQueryView;
  UpdateResultView;
  RebuildProfileList;
end;


procedure TLayaApp.RebuildProfileList;
var
  List: PUnicodeStringCollection;
  I: Integer;
  DisplayName: UnicodeString;
begin
  if FProfileList = nil then
    Exit;
  if FProfiles.Count = 0 then
    Exit;

  List := New(PUnicodeStringCollection, Init(FProfiles.Count + 1, 4));
  if List = nil then
    Exit;

  for I := 0 to FProfiles.Count - 1 do
  begin
    DisplayName := UnicodeString(FProfiles[I]);
    if DisplayName = FSelectedProfile then
      DisplayName := DisplayName + '  [ОБРАНО]';
    if ContainsName(FLoaded, UnicodeString(FProfiles[I])) then
      DisplayName := DisplayName + '  [завантажено]';
    List^.AtInsert(I, DisplayName);
  end;

  FProfileList^.NewList(List);
  I := FProfiles.IndexOf(UTF8Encode(FSelectedProfile));
  if I >= 0 then
    FProfileList^.FocusItemNum(I);
  UpdateInfo;
end;

function TLayaApp.SelectedProfile: UnicodeString;
begin
  Result := FSelectedProfile;
end;

procedure TLayaApp.UpdateInfo;
var
  S: UnicodeString;
  I: Integer;
begin
  S := 'API: ' + UnicodeString(ApiUrl) + #13#10;
  if FOnline then
    S := S + 'Стан: ONLINE  |  GPU/CPU: ' + FDevice + #13#10
  else
    S := S + 'Стан: OFFLINE' + #13#10;

  if FSelectedProfile = '' then
    S := S + 'Модель: не вибрана' + #13#10
  else
  begin
    S := S + 'Модель: ' + FSelectedProfile;
    if ContainsName(FLoaded, FSelectedProfile) then
      S := S + ' [завантажена]'
    else
      S := S + ' [не завантажена]';
    S := S + #13#10;
  end;

  // Повний стан /health. Раніше тут було три рядки, а шість полів
  // завантажувалися й викидалися.
  S := S + #13#10;
  S := S + 'Пристрій:       ' + FDevice + #13#10;
  S := S + 'У пам’яті:      ' + IntToStr(FLoaded.Count) + ' / ' +
    IntToStr(FMaxLoaded) + #13#10;
  S := S + 'Зареєстровано:  ' + IntToStr(FRegisteredCount) + ' профілів' + #13#10;
  S := S + 'Типовий:        ';
  if FDefaultProfile = '' then
    S := S + '—'
  else
    S := S + FDefaultProfile;
  S := S + #13#10;
  S := S + 'Автозавантаж.:  ';
  if FAutoLoadDefault then
    S := S + 'так'
  else
    S := S + 'ні';
  S := S + #13#10;

  // Помилка завантаження мусить бути видна ЗАВЖДИ, а не лише в статусі:
  // статус перезаписується наступною ж дією, і причина зникає.
  if FProfileLoadError <> '' then
  begin
    S := S + 'Помилка:        ' + FProfileLoadError + #13#10;
    S := S + '                (F5 — повторити завантаження)' + #13#10;
  end
  else
    S := S + 'Помилка:        —' + #13#10;

  // Метадані вибраного профілю з profile_details.
  if FSelectedProfile <> '' then
  begin
    I := FProfiles.IndexOf(UnicodeString(FSelectedProfile));
    if (I >= 0) and (I < FProfileRoles.Count) then
    begin
      if FProfileRoles[I] <> '' then
        S := S + 'Роль:           ' + UnicodeString(FProfileRoles[I]) + #13#10;
      if FProfileSources[I] <> '' then
        S := S + 'Джерело:        ' + UnicodeString(FProfileSources[I]) + #13#10;
      if FProfileDescriptions[I] <> '' then
        S := S + 'Опис:           ' + UnicodeString(FProfileDescriptions[I]) + #13#10;
    end;
  end;

  S := S + 'Автовизначення: ';
  if FAutoTaskDetection then
    S := S + 'так'
  else
    S := S + 'ні';
  S := S + #13#10;

  // Деталі останнього прогнозу.
  if FLastAnswerSummary <> '' then
  begin
    S := S + #13#10 + 'Останній прогноз:' + #13#10;
    S := S + '  профіль: ' + FLastAnswerProfile + #13#10;
    S := S + '  час:     ' + IntToStr(FLastAnswerMillis) + ' мс' + #13#10;
    S := S + '  розмір:  ' + IntToStr(FLastAnswerBytes) + ' байт' + #13#10;
    S := S + '  (F8 — сирій JSON)' + #13#10;
  end;

  S := S + #13#10 + 'Статус: ' + FLastStatus;

  if FInfoView <> nil then
  begin
    FInfoView^.Text := S;
    FInfoView^.DrawView;
  end;
  UpdateQueryView;
  UpdateResultView;
end;

procedure TLayaApp.UpdateQueryView;
var
  Items: PUnicodeStringCollection;
  TextValue, Paragraph: UnicodeString;
  I, StartAt, ItemCount: Integer;
begin
  if FPromptList = nil then
    Exit;

  Items := New(PUnicodeStringCollection, Init(8, 4));
  if Items = nil then
    Exit;

  ItemCount := 0;
  TextValue := FLastQuery;
  if TextValue = '' then
    AppendWrappedLine(Items, ItemCount,
      'Тут відображатиметься останній надісланий запит.',
      FPromptWrapWidth)
  else
  begin
    StartAt := 1;
    I := 1;
    while I <= Length(TextValue) do
    begin
      if (TextValue[I] = #10) or (TextValue[I] = #13) then
      begin
        Paragraph := Copy(TextValue, StartAt, I - StartAt);
        AppendWrappedLine(Items, ItemCount, Paragraph, FPromptWrapWidth);
        if (TextValue[I] = #13) and (I < Length(TextValue)) and
          (TextValue[I + 1] = #10) then
          Inc(I);
        StartAt := I + 1;
      end;
      Inc(I);
    end;
    Paragraph := Copy(TextValue, StartAt, Length(TextValue) - StartAt + 1);
    AppendWrappedLine(Items, ItemCount, Paragraph, FPromptWrapWidth);
  end;

  FPromptList^.NewList(Items);
  FPromptList^.FocusItemNum(0);
  FPromptList^.DrawView;
end;

procedure TLayaApp.UpdateResultView;
var
  Items: PUnicodeStringCollection;
  TextValue, Paragraph: UnicodeString;
  I, StartAt, ItemCount: Integer;
begin
  if FResultList = nil then
    Exit;

  Items := New(PUnicodeStringCollection, Init(16, 8));
  if Items = nil then
    Exit;

  ItemCount := 0;
  TextValue := FResultText;
  if TextValue = '' then
    AppendWrappedLine(Items, ItemCount,
      'Відповідь моделі з’явиться тут після виконання запиту.',
      FResultWrapWidth)
  else
  begin
    StartAt := 1;
    I := 1;
    while I <= Length(TextValue) do
    begin
      if (TextValue[I] = #10) or (TextValue[I] = #13) then
      begin
        Paragraph := Copy(TextValue, StartAt, I - StartAt);
        AppendWrappedLine(Items, ItemCount, Paragraph, FResultWrapWidth);
        if (TextValue[I] = #13) and (I < Length(TextValue)) and
          (TextValue[I + 1] = #10) then
          Inc(I);
        StartAt := I + 1;
      end;
      Inc(I);
    end;
    Paragraph := Copy(TextValue, StartAt, Length(TextValue) - StartAt + 1);
    AppendWrappedLine(Items, ItemCount, Paragraph, FResultWrapWidth);
  end;

  FResultList^.NewList(Items);
  FResultList^.FocusItemNum(0);
  FResultList^.DrawView;
end;

procedure TLayaApp.CopyAnswer;
begin
  if FResultText = '' then
  begin
    FLastStatus := 'Ще немає відповіді для копіювання.';
    UpdateInfo;
    Exit;
  end;

  {$IFDEF MSWINDOWS}
  if CopyUnicodeToClipboard(FResultText) then
    FLastStatus := 'Відповідь скопійовано в буфер обміну Windows.'
  else
    FLastStatus := 'Не вдалося записати відповідь у буфер обміну Windows.';
  {$ELSE}
  FLastStatus := 'Копіювання в буфер обміну доступне у Windows-збірці.';
  {$ENDIF}
  UpdateInfo;
end;

procedure TLayaApp.RefreshBackend;
var
  Data, Items, Details, Entry: TJSONData;
  I: Integer;
begin
  FOnline := False;
  FProfiles.Clear;
  FLoaded.Clear;

  try
    Data := ParseJson(HttpGet('/health'));
    try
      Items := FindData(Data, 'profiles');
      if (Items <> nil) and (Items.JSONType = jtArray) then
        for I := 0 to TJSONArray(Items).Count - 1 do
          FProfiles.Add(TJSONArray(Items).Items[I].AsString);

      Items := FindData(Data, 'loaded');
      if (Items <> nil) and (Items.JSONType = jtArray) then
        for I := 0 to TJSONArray(Items).Count - 1 do
          FLoaded.Add(TJSONArray(Items).Items[I].AsString);

      // Метадані профілів: role, description, source. Списки йдуть
      // паралельно FProfiles, тож індекс спільний.
      FProfileRoles.Clear;
      FProfileDescriptions.Clear;
      FProfileSources.Clear;
      Details := FindData(Data, 'profile_details');
      for I := 0 to FProfiles.Count - 1 do
      begin
        Entry := nil;
        if (Details <> nil) and (Details.JSONType = jtObject) then
          Entry := FindData(Details, FProfiles[I]);
        if (Entry <> nil) and (Entry.JSONType = jtObject) then
        begin
          FProfileRoles.Add(JsonText(Entry, 'role', ''));
          FProfileDescriptions.Add(JsonText(Entry, 'description', ''));
          FProfileSources.Add(JsonText(Entry, 'source', ''));
        end
        else
        begin
          FProfileRoles.Add('');
          FProfileDescriptions.Add('');
          FProfileSources.Add('');
        end;
      end;

      FAutoTaskDetection := JsonBool(Data, 'auto_task_detection', False);

      FDevice := JsonText(Data, 'device', 'невідомо');
      FDefaultProfile := JsonText(Data, 'default_profile', '');
      FStartupLoadError := JsonText(Data, 'load_error', '');

      // Решта /health. Раніше ці поля завантажувалися й викидалися.
      FProfileLoadError := JsonText(Data, 'load_error', '');
      FMaxLoaded := JsonInt(Data, 'max_loaded', 0);
      FAutoLoadDefault := JsonBool(Data, 'auto_load_default', False);
      Items := FindData(Data, 'registered');
      if (Items <> nil) and (Items.JSONType = jtArray) then
        FRegisteredCount := TJSONArray(Items).Count
      else
        FRegisteredCount := 0;
      FOnline := True;
      if FStartupLoadError <> '' then
        FLastStatus := 'Автозавантаження ' + FDefaultProfile +
          ' не вдалося. Натисни F5 для повтору: ' + FStartupLoadError
      else if FLoaded.Count > 0 then
        FLastStatus := 'Backend готовий; автоматично завантажено ' +
          UnicodeString(FLoaded[0]) + '.'
      else if FDefaultProfile <> '' then
        FLastStatus := 'Backend готовий; модель ' + FDefaultProfile +
          ' ще не завантажена. Натисни F5.'
      else
        FLastStatus := 'Зв’язок із локальним backend встановлено.';
    finally
      Data.Free;
    end;
  except
    on E: Exception do
    begin
      FDevice := '—';
      FMaxLoaded := 0;
      FAutoLoadDefault := False;
      FRegisteredCount := 0;
      FProfileLoadError := '';
      FProfileRoles.Clear;
      FProfileDescriptions.Clear;
      FProfileSources.Clear;
      FAutoTaskDetection := False;
      FLastStatus := 'Backend недоступний: ' + UnicodeString(E.Message);
    end;
  end;

  if (FSelectedProfile = '') or not ContainsName(FProfiles, FSelectedProfile) then
  begin
    FSelectedProfile := '';
    if FLoaded.Count > 0 then
      FSelectedProfile := UnicodeString(FLoaded[0]);
    if (FSelectedProfile = '') and (FDefaultProfile <> '') and
      ContainsName(FProfiles, FDefaultProfile) then
      FSelectedProfile := FDefaultProfile;
    if (FSelectedProfile = '') and (FProfiles.Count > 0) then
      FSelectedProfile := UnicodeString(FProfiles[0]);
  end;

  RebuildProfileList;
  UpdateInfo;
end;

procedure TLayaApp.SelectProfile;
var
  R: Objects.TRect;
  Dialog: PDialog;
  Scroll: PScrollBar;
  ListBox: PListBox;
  List: PUnicodeStringCollection;
  I, SelectedIndex: Integer;
  DisplayName: UnicodeString;
  DialogResult: Word;
begin
  if not FOnline then
  begin
    FLastStatus := 'Backend недоступний. Натисни F2 після запуску сервера.';
    UpdateInfo;
    Exit;
  end;

  if FProfiles.Count = 0 then
  begin
    FLastStatus := 'Backend не повідомив жодної доступної моделі.';
    UpdateInfo;
    Exit;
  end;

  R.Assign(8, 3, 72, 19);
  Dialog := New(PDialog, Init(R, 'Вибір моделі Laya'));
  if Dialog = nil then
    Exit;

  R.Assign(3, 2, 59, 3);
  Dialog^.Insert(New(PStaticText, Init(R,
    'Вибери модель стрілками або мишкою, потім натисни Enter.')));

  R.Assign(60, 3, 61, 14);
  Scroll := New(PScrollBar, Init(R));
  R.Assign(3, 3, 60, 14);
  ListBox := New(PListBox, Init(R, 1, Scroll));
  Dialog^.Insert(Scroll);
  Dialog^.Insert(ListBox);

  List := New(PUnicodeStringCollection, Init(FProfiles.Count + 1, 4));
  if List <> nil then
  begin
    for I := 0 to FProfiles.Count - 1 do
    begin
      DisplayName := UnicodeString(FProfiles[I]);
      // Роль із profile_details — щоб було видно, що це за профіль,
      // ще до завантаження.
      if (I < FProfileRoles.Count) and (FProfileRoles[I] <> '') then
        DisplayName := DisplayName + '  ·  ' + UnicodeString(FProfileRoles[I]);
      if ContainsName(FLoaded, DisplayName) then
        DisplayName := DisplayName + '  [завантажено]';
      List^.AtInsert(I, DisplayName);
    end;
    ListBox^.NewList(List);
  end;

  SelectedIndex := FProfiles.IndexOf(UTF8Encode(FSelectedProfile));
  if (SelectedIndex < 0) and (FProfiles.Count > 0) then
    SelectedIndex := 0;
  if SelectedIndex >= 0 then
    ListBox^.FocusItemNum(SelectedIndex);

  R.Assign(17, 13, 31, 15);
  Dialog^.Insert(New(PButton, Init(R, '~О~брати', cmOK, bfDefault)));
  R.Assign(33, 13, 47, 15);
  Dialog^.Insert(New(PButton, Init(R, '~С~касувати', cmCancel, bfNormal)));

  DialogResult := Desktop^.ExecView(Dialog);
  if (DialogResult = cmOK) and (ListBox <> nil) then
  begin
    SelectedIndex := ListBox^.Focused;
    if (SelectedIndex >= 0) and (SelectedIndex < FProfiles.Count) then
    begin
      FSelectedProfile := UnicodeString(FProfiles[SelectedIndex]);
      FResultText := '';
      FLastStatus := 'Вибрано модель: ' + FSelectedProfile +
        '. Натисни F5, щоб завантажити її.';
    end;
  end;
  Dispose(Dialog, Done);
  RebuildProfileList;
end;

procedure TLayaApp.LoadSelectedProfile;
var
  Profile: UnicodeString;
  Request: TJSONObject;
begin
  if not FOnline then
  begin
    FLastStatus := 'Спочатку запусти локальний Python backend.';
    UpdateInfo;
    Exit;
  end;

  Profile := SelectedProfile;
  if Profile = '' then
  begin
    FLastStatus := 'Спочатку натисни F4 і вибери модель.';
    UpdateInfo;
    Exit;
  end;

  try
    Request := TJSONObject.Create;
    try
      Request.Add('profile', UTF8Encode(Profile));
      HttpPost('/load', UTF8String(UTF8Encode(Request.AsJSON)));
    finally
      Request.Free;
    end;
    RefreshBackend;
    FLastStatus := 'Профіль завантажено: ' + Profile;
    RebuildProfileList;
  except
    on E: Exception do
    begin
      FLastStatus := 'Помилка завантаження: ' + UnicodeString(E.Message);
      UpdateInfo;
    end;
  end;
end;

procedure TLayaApp.UnloadSelectedProfile;
var
  Profile: UnicodeString;
  Request: TJSONObject;
begin
  if not FOnline then
  begin
    FLastStatus := 'Backend недоступний.';
    UpdateInfo;
    Exit;
  end;

  Profile := SelectedProfile;
  if Profile = '' then
  begin
    FLastStatus := 'Не вибрано профіль.';
    UpdateInfo;
    Exit;
  end;

  try
    Request := TJSONObject.Create;
    try
      Request.Add('profile', UTF8Encode(Profile));
      HttpPost('/unload', UTF8String(UTF8Encode(Request.AsJSON)));
    finally
      Request.Free;
    end;
    RefreshBackend;
    FLastStatus := 'Профіль вивантажено: ' + Profile;
    RebuildProfileList;
  except
    on E: Exception do
    begin
      FLastStatus := 'Помилка вивантаження: ' + UnicodeString(E.Message);
      UpdateInfo;
    end;
  end;
end;

procedure TLayaApp.AskModel;
var
  Profile, Query, ResultText: UnicodeString;
  R: Objects.TRect;
  Dialog: PDialog;
  Input: PInputLine;
  SchemaResponse, Questions, ResponseData, Answers, Routing: TJSONData;
  Request: TJSONObject;
  Raw: UTF8String;
  Stage: UnicodeString;
  PredictStarted: TDateTime;
begin
  if not FOnline then
  begin
    FLastStatus := 'Backend недоступний.';
    UpdateInfo;
    Exit;
  end;

  Profile := SelectedProfile;
  if Profile = '' then
  begin
    FLastStatus := 'Спочатку натисни F4 і вибери модель.';
    UpdateInfo;
    Exit;
  end;

  if not ContainsName(FLoaded, Profile) then
  begin
    FLastStatus := 'Модель ' + Profile + ' ще не завантажена. Натисни F5.';
    UpdateInfo;
    Exit;
  end;

  Query := '';
  FResultText := '';
  R.Assign(5, 5, 75, 13);
  Dialog := New(PDialog, Init(R, 'Запит до Laya'));
  if Dialog = nil then
    Exit;

  R.Assign(3, 2, 65, 3);
  Dialog^.Insert(New(PStaticText, Init(R, 'Опиши технічну проблему:')));
  R.Assign(3, 4, 65, 5);
  Input := New(PInputLine, Init(R, 2048));
  Dialog^.Insert(Input);

  R.Assign(35, 6, 47, 8);
  Dialog^.Insert(New(PButton, Init(R, '~В~иконати', cmOK, bfDefault)));
  R.Assign(49, 6, 61, 8);
  Dialog^.Insert(New(PButton, Init(R, '~С~касувати', cmCancel, bfNormal)));

  if ExecuteDialog(Dialog, @Query) <> cmOK then
  begin
    FLastStatus := 'Запит скасовано.';
    UpdateInfo;
    Exit;
  end;

  Query := Trim(Query);
  if Query = '' then
  begin
    FLastStatus := 'Порожній запит не надіслано.';
    UpdateInfo;
    Exit;
  end;

  FLastQuery := Query;
  UpdateQueryView;
  FResultText := '';
  UpdateResultView;

  Stage := 'підготовка запиту';
  try
    FLastStatus := 'Отримую canonical schema та виконую прогноз...';
    UpdateInfo;

    Stage := 'HTTP GET /schema';
    SchemaResponse := ParseJson(HttpGet('/schema'));
    try
      Stage := 'перевірка questions schema';
      if SchemaResponse = nil then
        raise Exception.Create('Backend повернув порожню schema-відповідь');
      if SchemaResponse.JSONType <> jtObject then
        raise Exception.Create('Schema-відповідь має бути JSON-об’єктом');

      Questions := FindData(SchemaResponse, 'questions');
      if Questions = nil then
        raise Exception.Create('Backend не повернув canonical questions schema');
      if Questions.JSONType <> jtObject then
        raise Exception.Create('Поле questions має неочікуваний формат');

      Stage := 'формування JSON запиту';
      Request := TJSONObject.Create;
      try
        Request.Add('profile', UTF8Encode(Profile));
        Request.Add('state', UTF8Encode(Query));
        Request.Add('questions', ParseJson(UTF8String(Questions.AsJSON)));

        Stage := 'HTTP POST /predict';
        PredictStarted := Now;
        Raw := HttpPost('/predict', UTF8String(UTF8Encode(Request.AsJSON)));
        FLastAnswerMillis := Round((Now - PredictStarted) * 24 * 60 * 60 * 1000);
        FLastAnswerBytes := Length(Raw);
        FLastAnswerJson := UnicodeString(Raw);
        FLastAnswerProfile := FSelectedProfile;
      finally
        Request.Free;
      end;
    finally
      SchemaResponse.Free;
    end;

    Stage := 'розбір JSON-відповіді';
    ResponseData := ParseJson(Raw);
    try
      if ResponseData = nil then
        raise Exception.Create('Backend повернув порожню відповідь');
      if ResponseData.JSONType <> jtObject then
        raise Exception.Create('Відповідь прогнозу має бути JSON-об’єктом');

      Stage := 'читання answers';
      Answers := FindData(ResponseData, 'answers');
      if Answers = nil then
        raise Exception.Create('У відповіді відсутнє поле answers');
      if Answers.JSONType <> jtObject then
        raise Exception.Create('Поле answers має неочікуваний формат');
      Routing := FindData(ResponseData, 'routing');

      Stage := 'формування результату: domain';
      ResultText := 'Профіль: ' + Profile + #13#10 +
        'Маршрут: ' + JsonText(Routing, 'model', '—') + #13#10#13#10 +
        TaskSummary('ПІДСИСТЕМА', FindData(Answers, 'domain'));

      Stage := 'формування результату: failure';
      ResultText := ResultText + #13#10#13#10 +
        TaskSummary('МЕХАНІЗМ ЗБОЮ', FindData(Answers, 'failure')) + #13#10#13#10 +
        'Це прогноз моделі, а не підтверджений діагноз.';
    finally
      Stage := 'звільнення JSON-відповіді';
      ResponseData.Free;
    end;

    Stage := 'оновлення стану TUI';
    FLastStatus := 'Прогноз завершено.';
    FResultText := ResultText;
    UpdateInfo;
    if FResultList <> nil then
      FResultList^.Select;
  except
    on E: Exception do
    begin
      FResultText := '';
      FLastStatus := 'Помилка прогнозу [' + Stage + ']: ' +
        UnicodeString(E.ClassName) + ': ' + UnicodeString(E.Message);
      UpdateInfo;
    end;
  end;
end;

procedure TLayaApp.ShowAbout;
begin
  FResultText := '';
  FLastStatus :=
    'Vyshnia Terminal — локальна консоль Laya' + #13#10 +
    'Інтерфейс: Vyshnia / Free Vision Unicode / Free Pascal' + #13#10 +
    'Backend: локальний Python/Laya API' + #13#10 +
    'Адреса: ' + UnicodeString(ApiUrl) + #13#10#13#10 +
    'Інтерфейс не тренує модель і не змінює ваги.';
  UpdateInfo;
end;

{ Огляд канонічної схеми запитань.

  Підписи міток НЕ дублюються в Pascal: усе приходить із /schema, чиє
  джерело істини — scripts/schema.py. Якщо схема зміниться, UI покаже нову
  без перезбирання.

  Доступ до JSON — індексний (Names[i], Items[i]), а не через енумератори:
  у fpjson TJSONObject і TJSONArray віддають різні типи елементів, і
  змішувати їх у циклі for-in не можна. }
procedure TLayaApp.ShowSchema;
var
  Raw: UTF8String;
  Data, Questions, Question, Labels: TJSONData;
  S: UnicodeString;
  I, J, LabelCount: Integer;
  QuestionName: string;
begin
  if not FOnline then
  begin
    FLastStatus := 'Backend недоступний — схему взяти нема звідки.';
    UpdateInfo;
    Exit;
  end;

  FLastStatus := 'Отримую canonical schema...';
  UpdateInfo;

  try
    Raw := HttpGet('/schema');
    Data := ParseJson(Raw);
    try
      Questions := FindData(Data, 'questions');
      if (Questions = nil) or (Questions.JSONType <> jtObject) then
      begin
        FLastStatus := 'Backend не повернув canonical questions schema.';
        UpdateInfo;
        Exit;
      end;

      S := 'Канонічна схема запитань' + #13#10 +
        'Джерело істини: scripts/schema.py через /schema' + #13#10 +
        'Підписи в UI не дублюються.' + #13#10#13#10;

      for I := 0 to TJSONObject(Questions).Count - 1 do
      begin
        QuestionName := TJSONObject(Questions).Names[I];
        Question := TJSONObject(Questions).Items[I];

        S := S + '=== ' + UnicodeString(QuestionName) + ' ===' + #13#10;

        if Question.JSONType = jtObject then
        begin
          S := S + 'тип: ' + JsonText(Question, 'type', '—') + #13#10;

          // Мітки можуть бути масивом рядків або об'єктом «ключ → опис».
          Labels := FindData(Question, 'labels');
          if (Labels <> nil) and (Labels.JSONType = jtArray) then
          begin
            LabelCount := TJSONArray(Labels).Count;
            S := S + 'міток: ' + IntToStr(LabelCount) + #13#10;
            for J := 0 to LabelCount - 1 do
              S := S + '  · ' + UnicodeString(TJSONArray(Labels).Items[J].AsString) + #13#10;
          end
          else
          begin
            Labels := FindData(Question, 'options');
            if (Labels <> nil) and (Labels.JSONType = jtObject) then
            begin
              LabelCount := TJSONObject(Labels).Count;
              S := S + 'міток: ' + IntToStr(LabelCount) + #13#10;
              for J := 0 to LabelCount - 1 do
                S := S + '  · ' +
                  UnicodeString(TJSONObject(Labels).Names[J]) + #13#10;
            end
            else
              S := S + 'міток: 0 (немає ні labels, ні options)' + #13#10;
          end;

          S := S + #13#10;
        end;
      end;

      FSchemaText := S;
      FResultText := S;
      FLastStatus := 'Схему завантажено. Дивись панель відповіді.';
    finally
      Data.Free;
    end;
  except
    on E: Exception do
      FLastStatus := 'Не вдалося взяти схему: ' + UnicodeString(E.Message);
  end;
  UpdateInfo;
end;

{ Сирій JSON останнього прогнозу — для звірки з тим, що показав UI. }
procedure TLayaApp.ShowLastJson;
begin
  if FLastAnswerJson = '' then
  begin
    FLastStatus := 'Ще не було жодного прогнозу — сирого JSON немає.';
    UpdateInfo;
    Exit;
  end;
  FResultText := FLastAnswerJson;
  FLastStatus := 'Сирий JSON останнього прогнозу (' +
    IntToStr(FLastAnswerBytes) + ' байт, ' +
    IntToStr(FLastAnswerMillis) + ' мс).';
  UpdateInfo;
end;

{ Діагностика: версія бекенду, лічильники запитів, шлях до конфігурації.

  Навіщо. Коли TUI поводиться дивно, перше питання — «а що взагалі
  відбувалося». Без цього вікна доводиться вірити логу бекенду, якого
  користувач не бачить. }
procedure TLayaApp.ShowDiagnostics;
var
  S: UnicodeString;
begin
  S := 'Діагностика Vyshnia Terminal' + #13#10#13#10;

  S := S + 'Адреса backend:  ' + UnicodeString(ApiUrl) + #13#10;
  S := S + 'Версія backend:  ';
  if ServerVersion = '' then
    S := S + '— (заголовок Server не прийшов)'
  else
    S := S + UnicodeString(ServerVersion);
  S := S + #13#10;

  S := S + 'Конфігурація:    real_world/serving/profiles.yaml' + #13#10;
  S := S + 'Схема:           scripts/schema.py (через /schema)' + #13#10;
  S := S + 'Стан:            ';
  if FOnline then
    S := S + 'ONLINE'
  else
    S := S + 'OFFLINE';
  S := S + #13#10#13#10;

  S := S + 'Запитів усього:  ' + IntToStr(HttpRequestCount) + #13#10;
  S := S + 'З них невдалих:  ' + IntToStr(HttpFailureCount) + #13#10;
  S := S + 'Останній шлях:   ';
  if HttpLastPath = '' then
    S := S + '—'
  else
    S := S + UnicodeString(HttpLastPath);
  S := S + #13#10;
  S := S + 'Останній час:    ' + IntToStr(HttpLastMillis) + ' мс' + #13#10;
  S := S + 'Останній прогноз:' + #13#10;
  S := S + '  профіль: ' + FLastAnswerProfile + #13#10;
  S := S + '  час:     ' + IntToStr(FLastAnswerMillis) + ' мс' + #13#10;
  S := S + '  розмір:  ' + IntToStr(FLastAnswerBytes) + ' байт' + #13#10;

  FResultText := S;
  FLastStatus := 'Діагностика. Лічильники живуть з початку сеансу.';
  UpdateInfo;
end;

procedure TLayaApp.HandleEvent(var Event: TEvent);
begin
  inherited HandleEvent(Event);
  if Event.What = evCommand then
  begin
    case Event.Command of
      cmLayaRefresh: RefreshBackend;
      cmLayaSelect: SelectProfile;
      cmLayaLoad: LoadSelectedProfile;
      cmLayaUnload: UnloadSelectedProfile;
      cmLayaAsk: AskModel;
      cmLayaAbout: ShowAbout;
      cmLayaCopy: CopyAnswer;
      cmLayaSchema: ShowSchema;
      cmLayaJson: ShowLastJson;
      cmLayaDiag: ShowDiagnostics;
      else
        Exit;
    end;
    ClearEvent(Event);
  end;
end;

procedure ParseArguments;
var
  I: Integer;
begin
  ApiUrl := DEFAULT_API_URL;
  I := 1;
  while I <= ParamCount do
  begin
    if (ParamStr(I) = '--url') and (I < ParamCount) then
    begin
      Inc(I);
      ApiUrl := ParamStr(I);
    end
    else if ParamStr(I) = '--help' then
    begin
      WriteLn('Usage: LayaTui [--url http://127.0.0.1:8765]');
      Halt(0);
    end;
    Inc(I);
  end;
  while (Length(ApiUrl) > 0) and (ApiUrl[Length(ApiUrl)] = '/') do
    Delete(ApiUrl, Length(ApiUrl), 1);
end;

begin
  ParseArguments;
  MyApp.Init;
  MyApp.Run;
  MyApp.Done;
end.
