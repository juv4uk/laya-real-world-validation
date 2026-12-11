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
  cmLayaRawJson = 1109;
  cmLayaDiagnostics = 1110;

type
  TLayaApp = object(TApplication)
    FProfiles: TStringList;
    FLoaded: TStringList;
    FProfileList: PListBox;
    FInfoView: PListBox;
    FInfoScroll: PScrollBar;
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
    // Стан, який бекенд уже віддає в /health. Раніше частина полів
    // губилася: TUI їх читав і не показував.
    FRegistered: TStringList;
    FMaxLoaded: Integer;
    FAutoLoadDefault: Boolean;
    FAutoTaskDetection: Boolean;
    FServerVersion: UnicodeString;
    FConfigPath: UnicodeString;
    FProfileRole: UnicodeString;
    FProfileDescription: UnicodeString;
    // Деталі останнього прогнозу.
    FLastPredictProfile: UnicodeString;
    FLastPredictMs: Int64;
    FLastPredictBytes: Integer;
    FRawJson: UnicodeString;
    FChosenDomain: UnicodeString;
    FChosenFailure: UnicodeString;
    FRequestCount: Integer;
    FFailureCount: Integer;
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
    procedure ShowSchema;
    procedure ShowRawJson;
    procedure ShowDiagnostics;
    procedure ShowAbout;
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

function JsonBool(Parent: TJSONData; const Key: string;
  const DefaultValue: Boolean): Boolean;
var
  Value: TJSONData;
begin
  Value := FindData(Parent, Key);
  if Value = nil then
    Exit(DefaultValue);
  if Value.JSONType <> jtBoolean then
    Exit(DefaultValue);
  Result := Value.AsBoolean;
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

function HttpGet(const Path: string): UTF8String;
var
  Client: TFPHTTPClient;
begin
  Client := TFPHTTPClient.Create(nil);
  try
    Client.ConnectTimeout := 5000;
    Client.IOTimeout := 5000; // Health and schema requests must not freeze the UI for 30 minutes.
    Client.AddHeader('Accept', 'application/json');
    Result := UTF8String(Client.Get(ApiUrl + Path));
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
  FRegistered := TStringList.Create;
  FMaxLoaded := 0;
  FAutoLoadDefault := False;
  FAutoTaskDetection := False;
  FServerVersion := '';
  FConfigPath := '';
  FProfileRole := '';
  FProfileDescription := '';
  FLastPredictProfile := '';
  FLastPredictMs := 0;
  FLastPredictBytes := 0;
  FRawJson := '';
  FChosenDomain := '';
  FChosenFailure := '';
  FRequestCount := 0;
  FFailureCount := 0;
  FProfileList := nil;
  FInfoView := nil;
  FInfoScroll := nil;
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
  BuildWorkspace;
  RefreshBackend;
end;

destructor TLayaApp.Done;
begin
  inherited Done;
  FLoaded.Free;
  FRegistered.Free;
  FProfiles.Free;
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
      NewItem('~Д~іагностика', '', kbNoKey, cmLayaDiagnostics, hcNoContext,
      NewItem('~В~ихід', '', kbAltX, cmQuit, hcNoContext, nil)))),
    NewSubMenu('~М~одель', hcNoContext,
      NewMenu(
        NewItem('~О~новити стан', '', kbF2, cmLayaRefresh, hcNoContext,
        NewItem('~В~ибрати модель', '', kbF4, cmLayaSelect, hcNoContext,
        NewItem('~З~авантажити профіль', '', kbF5, cmLayaLoad, hcNoContext,
        NewItem('~В~ивантажити профіль', '', kbF6, cmLayaUnload, hcNoContext,
        nil))))),
      NewSubMenu('~З~апит', hcNoContext,
        NewMenu(
          NewItem('~П~оставити запит', '', kbF3, cmLayaAsk, hcNoContext,
          NewItem('~К~опіювати відповідь', '', kbF7, cmLayaCopy, hcNoContext,
          NewItem('С~х~ема запитань', '', kbNoKey, cmLayaSchema, hcNoContext,
          NewItem('~С~ирий JSON', '', kbF8, cmLayaRawJson, hcNoContext, nil))))),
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
      NewStatusKey('~F8~ JSON', kbF8, cmLayaRawJson,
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

  // Панель стану показує всі поля /health, а їх більше, ніж рядків у
  // відведеній смузі (5). Тому це прокручуваний список, а не статичний
  // текст: інакше половина полів просто обрізалася б.
  R.Assign(ContentRight - 1, 3, ContentRight, 8);
  FInfoScroll := New(PScrollBar, Init(R));
  R.Assign(30, 3, ContentRight - 1, 8);
  FInfoView := New(PListBox, Init(R, 1, FInfoScroll));
  FMainWindow^.Insert(FInfoScroll);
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

procedure SplitLines(const Text: UnicodeString; Lines: TStrings);
var
  Rest: UnicodeString;
  P: Integer;
begin
  Rest := Text;
  repeat
    P := Pos(#13#10, Rest);
    if P = 0 then
    begin
      Lines.Add(Rest);
      Break;
    end;
    Lines.Add(Copy(Rest, 1, P - 1));
    Rest := Copy(Rest, P + 2, Length(Rest));
  until False;
end;

procedure TLayaApp.UpdateInfo;
var
  S: UnicodeString;
  Flag: UnicodeString;
  LineList: TStringList;
  LineItems: PUnicodeStringCollection;
  I: Integer;
begin
  S := 'API: ' + UnicodeString(ApiUrl) + #13#10;
  if FOnline then
    S := S + 'Стан: ONLINE  |  Пристрій: ' + FDevice + #13#10
  else
    S := S + 'Стан: OFFLINE' + #13#10;

  // Усі поля /health, які бекенд уже віддає.
  S := S + 'У пам''яті: ' + UnicodeString(IntToStr(FLoaded.Count)) + ' / ' +
    UnicodeString(IntToStr(FMaxLoaded)) + #13#10;
  if FAutoLoadDefault then
    Flag := 'так'
  else
    Flag := 'ні';
  S := S + 'Типовий: ' + FDefaultProfile + #13#10;
  S := S + 'Автозавантаж.: ' + Flag + #13#10;
  S := S + 'Зареєстровано: ' + UnicodeString(IntToStr(FRegistered.Count)) + #13#10;
  if FAutoTaskDetection then
    Flag := 'так'
  else
    Flag := 'ні';
  S := S + 'Автовизначення: ' + Flag + #13#10;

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
  if FProfileRole <> '' then
    S := S + 'Роль: ' + FProfileRole + #13#10;

  // Помилка завантаження мусить бути видна завжди, поки вона не порожня:
  // раніше вона жила лише в одноразовому статусі й зникала з наступним.
  if FStartupLoadError <> '' then
    S := S + '!!! ПОМИЛКА: ' + FStartupLoadError + #13#10;

  if FLastPredictMs > 0 then
    S := S + 'Останній прогноз: ' + UnicodeString(IntToStr(FLastPredictMs)) +
      ' мс, ' + UnicodeString(IntToStr(FLastPredictBytes)) + ' Б' + #13#10;

  S := S + 'Статус: ' + FLastStatus;

  if FInfoView <> nil then
  begin
    LineList := TStringList.Create;
    try
      SplitLines(S, LineList);
      LineItems := New(PUnicodeStringCollection, Init(LineList.Count + 1, 0));
      if LineItems <> nil then
      begin
        for I := 0 to LineList.Count - 1 do
          LineItems^.AtInsert(I, UnicodeString(LineList[I]));
        FInfoView^.NewList(LineItems);
      end;
    finally
      LineList.Free;
    end;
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

      FDevice := JsonText(Data, 'device', 'невідомо');
      FDefaultProfile := JsonText(Data, 'default_profile', '');
      FStartupLoadError := JsonText(Data, 'load_error', '');

      // Раніше ці поля приходили й викидалися.
      FRegistered.Clear;
      Items := FindData(Data, 'registered');
      if (Items <> nil) and (Items.JSONType = jtArray) then
        for I := 0 to TJSONArray(Items).Count - 1 do
          FRegistered.Add(TJSONArray(Items).Items[I].AsString);

      FMaxLoaded := Trunc(JsonNumber(Data, 'max_loaded', 0));
      FAutoLoadDefault := JsonBool(Data, 'auto_load_default', False);
      FAutoTaskDetection := JsonBool(Data, 'auto_task_detection', False);
      FServerVersion := JsonText(Data, 'server_version', '');
      FConfigPath := JsonText(Data, 'profiles_config_path', '');

      // Метадані вибраного профілю — з profile_details, які віддає /health.
      FProfileRole := '';
      FProfileDescription := '';
      Details := FindData(Data, 'profile_details');
      if (Details <> nil) and (Details.JSONType = jtObject) and
         (FSelectedProfile <> '') then
      begin
        Entry := FindData(Details, string(UTF8Encode(FSelectedProfile)));
        if Entry <> nil then
        begin
          FProfileRole := JsonText(Entry, 'role', '');
          FProfileDescription := JsonText(Entry, 'description', '');
        end;
      end;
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
  T0: QWord;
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
        // Час міряємо навколо самого запиту, без побудови JSON.
        T0 := GetTickCount64;
        Raw := HttpPost('/predict', UTF8String(UTF8Encode(Request.AsJSON)));
        FLastPredictMs := Int64(GetTickCount64 - T0);
        FLastPredictBytes := Length(Raw);
        FLastPredictProfile := Profile;
        FRawJson := UnicodeString(Raw);
        Inc(FRequestCount);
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
      FChosenDomain := JsonText(FindData(Answers, 'domain'), 'choice', '');
      FChosenFailure := JsonText(FindData(Answers, 'failure'), 'choice', '');
      ResultText := 'Профіль: ' + Profile + #13#10 +
        'Маршрут: ' + JsonText(Routing, 'model', '—') + #13#10 +
        'Час: ' + UnicodeString(IntToStr(FLastPredictMs)) + ' мс' + #13#10 +
        'Розмір відповіді: ' + UnicodeString(IntToStr(FLastPredictBytes)) + ' Б' +
        #13#10#13#10 +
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
      Inc(FFailureCount);
      FLastStatus := 'Помилка прогнозу [' + Stage + ']: ' +
        UnicodeString(E.ClassName) + ': ' + UnicodeString(E.Message);
      UpdateInfo;
    end;
  end;
end;

// Розбиває довгий рядок на частини, щоб він умістився у список діалогу.
procedure WrapInto(Lines: TStrings; const Text: UnicodeString;
  Width: Integer; const Prefix: UnicodeString);
var
  Rest, Chunk: UnicodeString;
  Cut, I: Integer;
begin
  Rest := Text;
  while Length(Rest) > Width do
  begin
    Cut := Width;
    for I := Width downto 1 do
      if Rest[I] = ' ' then
      begin
        Cut := I;
        Break;
      end;
    Chunk := Copy(Rest, 1, Cut);
    Lines.Add(Prefix + Chunk);
    Rest := TrimLeft(Copy(Rest, Cut + 1, Length(Rest)));
  end;
  Lines.Add(Prefix + Rest);
end;

procedure TLayaApp.ShowSchema;
var
  R, DesktopRect: Objects.TRect;
  Dialog: PDialog;
  Scroll: PScrollBar;
  ListBox: PListBox;
  List: PUnicodeStringCollection;
  Data, Questions, Question, Criteria: TJSONData;
  Lines: TStringList;
  I, J, W, H, X, Y: Integer;
  Key, Label_, Chosen: UnicodeString;
  Mark: UnicodeString;
begin
  Lines := TStringList.Create;
  try
    try
      Data := ParseJson(HttpGet('/schema'));
      try
        Questions := FindData(Data, 'questions');
        if (Questions = nil) or (Questions.JSONType <> jtObject) then
        begin
          FLastStatus := 'Backend не повернув canonical questions schema.';
          UpdateInfo;
          Exit;
        end;

        // Підписи й описи беремо ТУТ, з /schema. У Pascal жодного
        // задубльованого тексту мітки — це вимога контракту.
        for I := 0 to TJSONObject(Questions).Count - 1 do
        begin
          Key := UnicodeString(TJSONObject(Questions).Names[I]);
          Question := TJSONObject(Questions).Items[I];
          if Key = 'domain' then
            Chosen := FChosenDomain
          else if Key = 'failure' then
            Chosen := FChosenFailure
          else
            Chosen := '';

          Lines.Add('');
          Lines.Add('=== ' + Key + ' ===');
          WrapInto(Lines, JsonText(Question, 'instructions', ''), 70, '  ');

          Criteria := FindData(Question, 'criteria');
          if (Criteria <> nil) and (Criteria.JSONType = jtObject) then
            for J := 0 to TJSONObject(Criteria).Count - 1 do
            begin
              Label_ := UnicodeString(TJSONObject(Criteria).Names[J]);
              if Label_ = Chosen then
                Mark := '  [>] '
              else
                Mark := '  [ ] ';
              Lines.Add(Mark + Label_);
              WrapInto(Lines, UnicodeString(
                TJSONObject(Criteria).Items[J].AsString), 66, '      ');
            end;
        end;
      finally
        Data.Free;
      end;
    except
      on E: Exception do
      begin
        FLastStatus := 'Помилка читання /schema: ' + UnicodeString(E.Message);
        UpdateInfo;
        Exit;
      end;
    end;

    Desktop^.GetExtent(DesktopRect);
    W := 76;
    H := 22;
    X := DesktopRect.A.X + ((DesktopRect.B.X - DesktopRect.A.X) - W) div 2;
    Y := DesktopRect.A.Y + ((DesktopRect.B.Y - DesktopRect.A.Y) - H) div 2;
    if X < DesktopRect.A.X then
      X := DesktopRect.A.X;
    if Y < DesktopRect.A.Y then
      Y := DesktopRect.A.Y;

    R.Assign(X, Y, X + W, Y + H);
    Dialog := New(PDialog, Init(R, 'Схема запитань (з /schema)'));
    if Dialog = nil then
      Exit;

    R.Assign(W - 3, 2, W - 2, H - 4);
    Scroll := New(PScrollBar, Init(R));
    Dialog^.Insert(Scroll);
    R.Assign(2, 2, W - 3, H - 4);
    ListBox := New(PListBox, Init(R, 1, Scroll));
    Dialog^.Insert(ListBox);

    List := New(PUnicodeStringCollection, Init(Lines.Count + 1, 4));
    if List <> nil then
    begin
      for I := 0 to Lines.Count - 1 do
        List^.AtInsert(I, UnicodeString(Lines[I]));
      ListBox^.NewList(List);
    end;

    R.Assign((W - 12) div 2, H - 3, (W - 12) div 2 + 12, H - 1);
    Dialog^.Insert(New(PButton, Init(R, '~О~К', cmOK, bfDefault)));

    Desktop^.ExecView(Dialog);
    Dispose(Dialog, Done);
  finally
    Lines.Free;
  end;
end;

procedure TLayaApp.ShowRawJson;
var
  R, DesktopRect: Objects.TRect;
  Dialog: PDialog;
  Scroll: PScrollBar;
  ListBox: PListBox;
  List: PUnicodeStringCollection;
  Lines: TStringList;
  I, W, H, X, Y: Integer;
  Text: UnicodeString;
begin
  if FRawJson = '' then
  begin
    FLastStatus := 'Сирий JSON ще порожній: виконай прогноз (F3).';
    UpdateInfo;
    Exit;
  end;

  Lines := TStringList.Create;
  try
    Text := StringReplace(FRawJson, #13#10, ' ', [rfReplaceAll]);
    Text := StringReplace(Text, #10, ' ', [rfReplaceAll]);
    WrapInto(Lines, Text, 70, '');

    Desktop^.GetExtent(DesktopRect);
    W := 76;
    H := 20;
    X := DesktopRect.A.X + ((DesktopRect.B.X - DesktopRect.A.X) - W) div 2;
    Y := DesktopRect.A.Y + ((DesktopRect.B.Y - DesktopRect.A.Y) - H) div 2;
    if X < DesktopRect.A.X then
      X := DesktopRect.A.X;
    if Y < DesktopRect.A.Y then
      Y := DesktopRect.A.Y;

    R.Assign(X, Y, X + W, Y + H);
    Dialog := New(PDialog, Init(R, 'Сира відповідь /predict'));
    if Dialog = nil then
      Exit;

    R.Assign(W - 3, 2, W - 2, H - 4);
    Scroll := New(PScrollBar, Init(R));
    Dialog^.Insert(Scroll);
    R.Assign(2, 2, W - 3, H - 4);
    ListBox := New(PListBox, Init(R, 1, Scroll));
    Dialog^.Insert(ListBox);

    List := New(PUnicodeStringCollection, Init(Lines.Count + 1, 4));
    if List <> nil then
    begin
      for I := 0 to Lines.Count - 1 do
        List^.AtInsert(I, UnicodeString(Lines[I]));
      ListBox^.NewList(List);
    end;

    R.Assign((W - 12) div 2, H - 3, (W - 12) div 2 + 12, H - 1);
    Dialog^.Insert(New(PButton, Init(R, '~О~К', cmOK, bfDefault)));

    Desktop^.ExecView(Dialog);
    Dispose(Dialog, Done);
  finally
    Lines.Free;
  end;
end;

procedure TLayaApp.ShowDiagnostics;
var
  R, DesktopRect: Objects.TRect;
  Dialog: PDialog;
  Info: UnicodeString;
  W, H, X, Y: Integer;
begin
  // Пункт 5 постановки: версія бекенду, лічильники запитів, останній час
  // відповіді, шлях до profiles.yaml. Усі значення або прийшли з /health,
  // або пораховані в TUI — жодного вигаданого.
  Info :=
    'Версія бекенду:   ' + FServerVersion + #13#10 +
    'Пристрій:         ' + FDevice + #13#10 +
    'Макс. у пам'яті:  ' + UnicodeString(IntToStr(FMaxLoaded)) + #13#10 +
    'Зареєстровано:    ' + UnicodeString(IntToStr(FRegistered.Count)) + #13#10 +
    'Запитів:          ' + UnicodeString(IntToStr(FRequestCount)) +
      '  (невдач: ' + UnicodeString(IntToStr(FFailureCount)) + ')' + #13#10 +
    'Останній прогноз: ' + UnicodeString(IntToStr(FLastPredictMs)) + ' мс, ' +
      UnicodeString(IntToStr(FLastPredictBytes)) + ' Б' + #13#10 +
    'API:              ' + UnicodeString(ApiUrl) + #13#10 +
    'Конфіг:           ' + FConfigPath;

  Desktop^.GetExtent(DesktopRect);
  W := 64;
  H := 15;
  X := DesktopRect.A.X + ((DesktopRect.B.X - DesktopRect.A.X) - W) div 2;
  Y := DesktopRect.A.Y + ((DesktopRect.B.Y - DesktopRect.A.Y) - H) div 2;
  if X < DesktopRect.A.X then
    X := DesktopRect.A.X;
  if Y < DesktopRect.A.Y then
    Y := DesktopRect.A.Y;

  R.Assign(X, Y, X + W, Y + H);
  Dialog := New(PDialog, Init(R, 'Діагностика Vyshnia Terminal'));
  if Dialog = nil then
    Exit;

  R.Assign(2, 2, W - 2, H - 4);
  Dialog^.Insert(New(PStaticText, Init(R, Info)));

  R.Assign((W - 12) div 2, H - 3, (W - 12) div 2 + 12, H - 1);
  Dialog^.Insert(New(PButton, Init(R, '~О~К', cmOK, bfDefault)));

  Desktop^.ExecView(Dialog);
  Dispose(Dialog, Done);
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
      cmLayaRawJson: ShowRawJson;
      cmLayaDiagnostics: ShowDiagnostics;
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
