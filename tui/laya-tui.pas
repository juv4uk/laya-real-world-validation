program LayaTui;

{$mode objfpc}{$H+}
{$codepage utf8}

uses
  {$IFDEF UNIX}fpwidestring,{$ENDIF}
  {$IFDEF MSWINDOWS}Windows,{$ENDIF}
  Objects, UDrivers, UViews, UMenus, UDialogs, UApp,
  Classes, SysUtils, fphttpclient, fpjson, jsonparser,
  status, schema_view;

const
  DEFAULT_API_URL = 'http://127.0.0.1:8765';

  cmLayaRefresh = 1101;
  cmLayaLoad = 1102;
  cmLayaUnload = 1103;
  cmLayaAsk = 1104;
  cmLayaAbout = 1105;
  cmLayaSelect = 1106;
  cmLayaCopy = 1107;
  cmLayaRawJson = 1108;
  cmLayaSchema = 1109;
  cmLayaStatus = 1110;
  cmLayaAskFree = 1111;

  // Бренд-знак Vyshnia: вишня на торті.
  //
  //   (o)
  //
  // Дужки читаються як поверхня торта, `o` — як вишня на ній. Знак
  // складається з трьох символів і є ЧИСТИМ ASCII: жодного ризику
  // tofu-квадрата в будь-якому шрифті чи терміналі. Саме тому окремий
  // текстовий fallback тут не потрібен — основний знак уже текстовий.
  //
  // Меню-бар Free Vision має висоту один рядок (`R.B.Y := R.A.Y + 1`),
  // тому багаторядковий піксельний малюнок там фізично не розміщується.
  // Цей знак обходить обмеження: він не малює торт, а позначає його.
  BRAND_MARK = '(o)';
  // Попередній знак лишається доступним для порівняння та відкату.
  BRAND_MARK_LEGACY = 'o-o';

  // Справжній текстовий рендеринг знака для вікна «Про Vyshnia Terminal».
  // У меню-барі вміщується лише триклітинний знак, тому повний малюнок
  // живе тут — у діалозі, де є місце на десять рядків.
  // Чистий ASCII: жодної залежності від шрифту.
  // Unicode-версія: напівблоки та затінення, доступні у Cascadia/Consolas.
  ABOUT_ART_UNICODE =
    '               ▄▄▄' +
    #13#10 +
    '            ╱ ▄█████▄' +
    #13#10 +
    '           ╱   ▀▀▀▀▀▀' +
    #13#10 +
    '          ╱' +
    #13#10 +
    '       ▄▄▄██▄▄' +
    #13#10 +
    '     ▄█████████▄' +
    #13#10 +
    '    ██▀▀████████▌' +
    #13#10 +
    '    ██▄▄▄███████▌' +
    #13#10 +
    '     ▀█████████▀' +
    #13#10 +
    '       ▀▀▀██▀▀▀' +
    #13#10 +
    ' ▄▄▄▄▄██▀▀▀██▄▄▀▀▄██▄▄▄▄▄▄' +
    #13#10 +
    ' █░░░░░░░░░░░░░░░░░░░░░░░█' +
    #13#10 +
    ' █▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒█' +
    #13#10 +
    ' █▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓█' +
    #13#10 +
    ' █▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒█' +
    #13#10 +
    ' █░░░░░░░░░░░░░░░░░░░░░░░█' +
    #13#10 +
    ' ▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀' +
    #13#10 +
    ' ▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔';

  ABOUT_ART =
    '           ,-.' +
    #13#10 +
    '          /  ,''' +
    #13#10 +
    '          /  /' +
    #13#10 +
    '         .--''.-''' +
    #13#10 +
    '          /  .  \' +
    #13#10 +
    '         |  '' .  |' +
    #13#10 +
    '          \     /' +
    #13#10 +
    '          `---''' +
    #13#10 +
    ' .-~~~~~~~~~~~~~~~~~~~~~-.' +
    #13#10 +
    '( ~  ~  ~  ~  ~  ~  ~  ~  )' +
    #13#10 +
    ' `-.__.-~~-.__.-~~-.____.-''' +
    #13#10 +
    '  | *  .  *  .  *  .  * |' +
    #13#10 +
    '  |=====================|' +
    #13#10 +
    '  | .  *  .  *  .  *  . |' +
    #13#10 +
    '  |_____________________|' +
    #13#10 +
    ' (_______________________)';

var
  { False — усі панелі й знак показуються без не-ASCII гліфів.
    Вмикається прапорцем --ascii або змінною LAYATUI_ASCII. }
  UseUnicodeMark: Boolean = True;

type
  { Dedicated red/inverse alert row for a non-empty backend load_error. }
  TErrorStaticText = object(TStaticText)
    function GetPalette: PPalette; virtual;
  end;
  PErrorStaticText = ^TErrorStaticText;

  TLayaApp = object(TApplication)
    FProfiles: TStringList;
    FLoaded: TStringList;
    FProfileList: PListBox;
    FInfoView: PStaticText;
    FErrorView: PErrorStaticText;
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
    // Повні панелі, зібрані з відповідей /health і /schema.
    FHealthPanel: UnicodeString;
    FSchemaPanel: UnicodeString;
    FHealthHasError: Boolean;
    // Деталі останнього прогнозу.
    FLastProfile: UnicodeString;
    FLastElapsedMs: Int64;
    FLastResponseBytes: Integer;
    FLastRawJson: UnicodeString;
    FLastDomainLabel: UnicodeString;
    FLastFailureLabel: UnicodeString;
    FLoadError: UnicodeString;
    FOnline: Boolean;
    constructor Init;
    destructor Done; virtual;
    procedure InitMenuBar; virtual;
    procedure InitStatusLine; virtual;
    procedure HandleEvent(var Event: TEvent); virtual;
    procedure BuildWorkspace;
    procedure RefreshBackend;
    procedure RefreshSchema;
    procedure RebuildProfileList;
    procedure SelectProfile;
    procedure UpdateInfo;
    procedure UpdateQueryView;
    procedure UpdateResultView;
    procedure CopyAnswer;
    procedure ShowLinesDialog(const Title, Content: UnicodeString);
    procedure ShowRawJson;
    procedure ShowSchema;
    procedure ShowFullStatus;
    function SelectedProfile: UnicodeString;
    procedure LoadSelectedProfile;
    procedure UnloadSelectedProfile;
    procedure AskModel;
    function PromptLine(const Title, Caption: UnicodeString;
      out Value: UnicodeString): Boolean;
    procedure AskFree;
    procedure ShowAbout;
  end;

var
  ApiUrl: string;
  BrandMark: string;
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

function TErrorStaticText.GetPalette: PPalette;
const
  { DOS attribute $4F: white foreground on a red background. This is a
    native Free Vision palette entry; it adds no terminal or UI dependency. }
  ErrorPalette: String[1] = #79;
begin
  Result := PPalette(@ErrorPalette);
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
    Part := Names[BestIndex] + ' ' + UnicodeString(FormatFloat('0.0', BestValue * 100) + '%');
    if Result = '' then
      Result := Part
    else
      Result := Result + '; ' + Part;
  end;
end;

function TaskSummary(const Title: UnicodeString; Answer: TJSONData;
  const Question: UnicodeString = ''): UnicodeString;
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
  if Question <> '' then
    Result := Title + ' — питання: ' + Question + #13#10 + '  Відповідь: ' + Choice;
  if Confidence >= 0 then
    Result := Result + '  (' + UnicodeString(FormatFloat('0.0', Confidence * 100) + '%') + ')';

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
  FLoadError := '';
  FLastFailureLabel := '';
  FOnline := False;
  BuildWorkspace;
  RefreshBackend;
  RefreshSchema;
end;

destructor TLayaApp.Done;
begin
  inherited Done;
  FLoaded.Free;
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
  // BrandMark is the cherry-on-the-cake sign `(o)`; it is pure ASCII, so it
  // renders in every terminal without a fallback path. The menu shows the
  // mark alone — the full art lives in the About dialog.
  // Лише знак, без підпису — як яблуко в меню macOS.
  Items := NewSubMenu(BrandMark, hcNoContext,
    NewMenu(
      NewItem('~П~ро Vyshnia Terminal', '', kbNoKey, cmLayaAbout, hcNoContext,
      NewItem('~В~ихід', '', kbAltX, cmQuit, hcNoContext, nil))),
    NewSubMenu('~М~одель', hcNoContext,
      NewMenu(
        NewItem('Повний стан', '', kbF12, cmLayaStatus, hcNoContext,
        NewItem('~О~новити стан', '', kbF2, cmLayaRefresh, hcNoContext,
        NewItem('~В~ибрати модель', '', kbF4, cmLayaSelect, hcNoContext,
        NewItem('~З~авантажити профіль', '', kbF5, cmLayaLoad, hcNoContext,
        NewItem('~В~ивантажити профіль', '', kbF6, cmLayaUnload, hcNoContext,
        nil)))))),
      NewSubMenu('~З~апит', hcNoContext,
        NewMenu(
          NewItem('~П~оставити запит', '', kbF3, cmLayaAsk, hcNoContext,
          NewItem('Вільне ~п~итання (будь-яка тема)', '', kbCtrlF3, cmLayaAskFree, hcNoContext,
          NewItem('Схема Laya', '', kbF8, cmLayaSchema, hcNoContext,
          NewItem('Сирий JSON', '', kbF9, cmLayaRawJson, hcNoContext,
          NewItem('~К~опіювати відповідь', '', kbF7, cmLayaCopy, hcNoContext, nil)))))),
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
      NewStatusKey('~^F3~ Вільне', kbCtrlF3, cmLayaAskFree,
      NewStatusKey('~F3~ Запит', kbF3, cmLayaAsk,
      NewStatusKey('~F4~ Модель', kbF4, cmLayaSelect,
      NewStatusKey('~F5~ Завантажити', kbF5, cmLayaLoad,
      NewStatusKey('~F6~ Вивантажити', kbF6, cmLayaUnload,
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

  R.Assign(30, 3, ContentRight, 7);
  FInfoView := New(PStaticText, Init(R, 'Backend ще не перевірено.'));
  FMainWindow^.Insert(FInfoView);

  R.Assign(30, 7, ContentRight, 8);
  FErrorView := New(PErrorStaticText, Init(R, ''));
  FMainWindow^.Insert(FErrorView);
  FErrorView^.Hide;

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
begin
  S := 'API: ' + UnicodeString(ApiUrl) + #13#10;
  if FOnline then
    S := S + 'Стан: ONLINE | GPU/CPU: ' + FDevice + #13#10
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

  { Помилка має власний рядок із червоним/інверсним атрибутом; він
    лишається видимим, доки backend не очистить load_error. }
  S := S + 'Статус: ' + FLastStatus;

  if FInfoView <> nil then
  begin
    FInfoView^.Text := S;
    FInfoView^.DrawView;
  end;
  if FErrorView <> nil then
  begin
    if FHealthHasError then
    begin
      FErrorView^.Text := '!!! ПОМИЛКА ЗАВАНТАЖЕННЯ: ' + FLoadError;
      FErrorView^.Show;
      FErrorView^.DrawView;
    end
    else
    begin
      FErrorView^.Text := '';
      FErrorView^.Hide;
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

procedure TLayaApp.ShowLinesDialog(const Title, Content: UnicodeString);
var
  ScreenRect, R: Objects.TRect;
  Dialog: PDialog;
  Scroll: PScrollBar;
  ListBox: PListBox;
  Items: PUnicodeStringCollection;
  Lines: TStringList;
  ScreenWidth, ScreenHeight, WindowWidth, WindowHeight: Integer;
  I, ItemCount, WrapWidth: Integer;
begin
  Lines := TStringList.Create;
  try
    Lines.Text := UTF8Encode(Content);
    if Lines.Count = 0 then
      Lines.Add('Немає даних для відображення.');

    Desktop^.GetExtent(ScreenRect);
    ScreenWidth := ScreenRect.B.X - ScreenRect.A.X;
    ScreenHeight := ScreenRect.B.Y - ScreenRect.A.Y;
    WindowWidth := ScreenWidth - 2;
    WindowHeight := ScreenHeight - 2;
    if WindowWidth > 90 then
      WindowWidth := 90;
    if WindowHeight > 24 then
      WindowHeight := 24;
    if WindowWidth < 42 then
      WindowWidth := 42;
    if WindowHeight < 12 then
      WindowHeight := 12;

    R.Assign((ScreenWidth - WindowWidth) div 2,
      (ScreenHeight - WindowHeight) div 2,
      (ScreenWidth + WindowWidth) div 2,
      (ScreenHeight + WindowHeight) div 2);
    Dialog := New(PDialog, Init(R, UTF8Encode(Title)));
    if Dialog = nil then
      Exit;

    R.Assign(WindowWidth - 4, 2, WindowWidth - 3, WindowHeight - 4);
    Scroll := New(PScrollBar, Init(R));
    R.Assign(2, 2, WindowWidth - 4, WindowHeight - 4);
    ListBox := New(PListBox, Init(R, 1, Scroll));
    Dialog^.Insert(Scroll);
    Dialog^.Insert(ListBox);

    Items := New(PUnicodeStringCollection, Init(Lines.Count + 1, 8));
    ItemCount := 0;
    WrapWidth := WindowWidth - 8;
    if Items <> nil then
    begin
      for I := 0 to Lines.Count - 1 do
        AppendWrappedLine(Items, ItemCount,
          UnicodeString(UTF8Decode(UTF8String(Lines[I]))), WrapWidth);
      ListBox^.NewList(Items);
    end;

    R.Assign((WindowWidth div 2) - 7, WindowHeight - 3,
      (WindowWidth div 2) + 7, WindowHeight - 1);
    Dialog^.Insert(New(PButton, Init(R, '~З~акрити', cmCancel, bfDefault)));
    Desktop^.ExecView(Dialog);
    Dispose(Dialog, Done);
  finally
    Lines.Free;
  end;
end;

procedure TLayaApp.ShowRawJson;
begin
  if FLastRawJson = '' then
  begin
    FLastStatus := 'Ще немає прогнозу: сирий JSON порожній.';
    UpdateInfo;
    Exit;
  end;
  ShowLinesDialog('Сирий JSON останнього прогнозу', FLastRawJson);
end;

procedure TLayaApp.ShowSchema;
begin
  if FSchemaPanel = '' then
    RefreshSchema;
  ShowLinesDialog('Повна схема Laya з GET /schema', FSchemaPanel);
end;

procedure TLayaApp.ShowFullStatus;
var
  Content: UnicodeString;
begin
  Content := 'GET /health та діагностика backend' + #13#10 +
    'Останній статус TUI: ' + FLastStatus + #13#10#13#10 + FHealthPanel;
  ShowLinesDialog('Повний стан Laya', Content);
end;

procedure TLayaApp.RefreshBackend;
var
  Data, Items: TJSONData;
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
      FLoadError := FStartupLoadError;
      // Уся панель стану збирається ТУТ, поки JSON ще живий.
      FHealthPanel := HealthPanel(Data) + #13#10 + DiagnosticsPanel(Data);
      FHealthHasError := HealthHasError(Data);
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
      FLoadError := '';
      FHealthPanel := 'Backend недоступний: ' + UnicodeString(E.Message) + #13#10;
      FHealthHasError := False;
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

procedure TLayaApp.RefreshSchema;
var
  Data: TJSONData;
begin
  { Схема береться лише з /schema. У Pascal немає жодного задубльованого
    підпису мітки: якщо бекенд не віддав схему, панель так і скаже. }
  try
    Data := ParseJson(HttpGet('/schema'));
    try
      FSchemaPanel := SchemaPanel(Data, FLastDomainLabel, FLastFailureLabel);
    finally
      Data.Free;
    end;
  except
    on E: Exception do
      FSchemaPanel := 'Схема недоступна: ' + UnicodeString(E.Message) + #13#10;
  end;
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
      RefreshBackend;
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
  DomainQuestion, FailureQuestion: UnicodeString;
  Request: TJSONObject;
  Raw: UTF8String;
  Stage: UnicodeString;
  StartedAt, ElapsedMs: QWord;
  ResponseBytes: Integer;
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
        DomainQuestion := JsonText(FindData(Questions, 'domain'), 'instructions', '');
        FailureQuestion := JsonText(FindData(Questions, 'failure'), 'instructions', '');
        Request.Add('state', UTF8Encode(Query));
        Request.Add('questions', ParseJson(UTF8String(Questions.AsJSON)));

        Stage := 'HTTP POST /predict';
        { Час міряємо в TUI навколо самого запиту, а не беремо з бекенда:
          так видно саме те, що відчуває користувач. }
        StartedAt := GetTickCount64;
        Raw := HttpPost('/predict', UTF8String(UTF8Encode(Request.AsJSON)));
        ElapsedMs := GetTickCount64 - StartedAt;
        ResponseBytes := Length(Raw);
        { Зберігаємо точну HTTP-відповідь, навіть якщо її подальший JSON-розбір
          завершиться помилкою: F9 лишається доступним для діагностики. }
        FLastProfile := Profile;
        FLastElapsedMs := Int64(ElapsedMs);
        FLastResponseBytes := ResponseBytes;
        FLastRawJson := UnicodeString(UTF8Decode(Raw));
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
      FLastDomainLabel := JsonText(FindData(Answers, 'domain'), 'choice', '');
      FLastFailureLabel := JsonText(FindData(Answers, 'failure'), 'choice', '');
      RefreshSchema;
      ResultText := 'Профіль: ' + Profile + #13#10 +
        'Маршрут: ' + JsonText(Routing, 'model', '—') + #13#10 +
        'Час: ' + IntToStr(Int64(ElapsedMs)) + ' мс' + #13#10 +
        'Розмір відповіді: ' + IntToStr(ResponseBytes) + ' Б' + #13#10 +
        'Запит: ' + Query + #13#10#13#10 +
        TaskSummary('ПІДСИСТЕМА', FindData(Answers, 'domain'),
          DomainQuestion);

      Stage := 'формування результату: failure';
      ResultText := ResultText + #13#10#13#10 +
        TaskSummary('МЕХАНІЗМ ЗБОЮ', FindData(Answers, 'failure'),
          FailureQuestion) + #13#10#13#10 +
        'Це прогноз моделі, а не підтверджений діагноз.';
    finally
      Stage := 'звільнення JSON-відповіді';
      ResponseData.Free;
    end;

    Stage := 'оновлення стану TUI';
    { /predict вже враховано в серверних лічильниках. Оновлюємо /health
      після відповіді, щоб F10 показував актуальні requests_total,
      requests_failed та last_response_ms, а не попередній кеш. }
    RefreshBackend;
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

function TLayaApp.PromptLine(const Title, Caption: UnicodeString;
  out Value: UnicodeString): Boolean;
var
  R: Objects.TRect;
  Dialog: PDialog;
  Input: PInputLine;
begin
  Value := '';
  Result := False;
  R.Assign(5, 5, 75, 13);
  Dialog := New(PDialog, Init(R, Title));
  if Dialog = nil then
    Exit;
  R.Assign(3, 2, 65, 3);
  Dialog^.Insert(New(PStaticText, Init(R, Caption)));
  R.Assign(3, 4, 65, 5);
  Input := New(PInputLine, Init(R, 2048));
  Dialog^.Insert(Input);
  R.Assign(35, 6, 47, 8);
  Dialog^.Insert(New(PButton, Init(R, '~О~К', cmOK, bfDefault)));
  R.Assign(49, 6, 61, 8);
  Dialog^.Insert(New(PButton, Init(R, '~С~касувати', cmCancel, bfNormal)));
  if ExecuteDialog(Dialog, @Value) <> cmOK then
    Exit;
  Value := Trim(Value);
  Result := Value <> '';
end;

procedure TLayaApp.AskFree;
var
  Profile, Query, Question, OptionsText, Part, ResultText: UnicodeString;
  Request, QuestionsObj, QuestionObj, Criteria: TJSONObject;
  ResponseData, Answers, Routing: TJSONData;
  Raw: UTF8String;
  StartedAt, ElapsedMs: QWord;
  I, Count: Integer;
begin
  if not FOnline then
  begin
    FLastStatus := 'Backend недоступний.';
    UpdateInfo;
    Exit;
  end;
  Profile := SelectedProfile;
  if (Profile = '') or (not ContainsName(FLoaded, Profile)) then
  begin
    FLastStatus := 'Спочатку вибери (F4) і завантаж (F5) модель.';
    UpdateInfo;
    Exit;
  end;
  if not PromptLine('Вільне питання 1/3', 'Текст, який треба оцінити:', Query) then
  begin
    FLastStatus := 'Вільне питання скасовано.';
    UpdateInfo;
    Exit;
  end;
  if not PromptLine('Вільне питання 2/3', 'Питання до моделі:', Question) then
  begin
    FLastStatus := 'Вільне питання скасовано.';
    UpdateInfo;
    Exit;
  end;
  if not PromptLine('Вільне питання 3/3',
    'Варіанти відповіді через кому (мінімум 2):', OptionsText) then
  begin
    FLastStatus := 'Вільне питання скасовано.';
    UpdateInfo;
    Exit;
  end;

  FLastQuery := Query;
  UpdateQueryView;
  FResultText := '';
  UpdateResultView;

  Request := TJSONObject.Create;
  try
    try
      Criteria := TJSONObject.Create;
      Count := 0;
      Part := '';
      OptionsText := OptionsText + ',';
      for I := 1 to Length(OptionsText) do
        if OptionsText[I] = ',' then
        begin
          Part := Trim(Part);
          if (Part <> '') and (Criteria.IndexOfName(UTF8Encode(Part)) < 0) then
          begin
            Criteria.Add(UTF8Encode(Part), UTF8Encode(Part));
            Inc(Count);
          end;
          Part := '';
        end
        else
          Part := Part + OptionsText[I];
      if Count < 2 then
      begin
        Criteria.Free;
        raise Exception.Create('потрібно щонайменше 2 різні варіанти');
      end;
      QuestionObj := TJSONObject.Create;
      QuestionObj.Add('type', 'choice');
      QuestionObj.Add('instructions', UTF8Encode(Question));
      QuestionObj.Add('criteria', Criteria);
      QuestionsObj := TJSONObject.Create;
      QuestionsObj.Add('free', QuestionObj);
      Request.Add('profile', UTF8Encode(Profile));
      Request.Add('state', UTF8Encode(Query));
      Request.Add('questions', QuestionsObj);

      FLastStatus := 'Виконую вільне питання...';
      UpdateInfo;
      StartedAt := GetTickCount64;
      Raw := HttpPost('/predict', UTF8String(UTF8Encode(Request.AsJSON)));
      ElapsedMs := GetTickCount64 - StartedAt;
      FLastRawJson := UnicodeString(UTF8Decode(Raw));

      ResponseData := ParseJson(Raw);
      try
        Answers := FindData(ResponseData, 'answers');
        Routing := FindData(ResponseData, 'routing');
        if Answers = nil then
          raise Exception.Create(JsonText(ResponseData, 'error', 'у відповіді немає answers'));
        ResultText := 'Профіль: ' + Profile + #13#10 +
          'Маршрут: ' + JsonText(Routing, 'model', '—') + #13#10 +
          'Час: ' + IntToStr(Int64(ElapsedMs)) + ' мс' + #13#10 +
          'Текст: ' + Query + #13#10#13#10 +
          TaskSummary('ВІЛЬНЕ ПИТАННЯ', FindData(Answers, 'free'), Question) +
          #13#10#13#10 + 'Це прогноз моделі, а не підтверджений факт.';
      finally
        ResponseData.Free;
      end;
      FLastStatus := 'Вільне питання виконано.';
      FResultText := ResultText;
      UpdateInfo;
      if FResultList <> nil then
        FResultList^.Select;
    except
      on E: Exception do
      begin
        FResultText := '';
        FLastStatus := 'Помилка вільного питання: ' + UnicodeString(E.Message);
        UpdateInfo;
      end;
    end;
  finally
    Request.Free;
  end;
end;

procedure TLayaApp.ShowAbout;
var
  R, DesktopRect: Objects.TRect;
  Dialog: PDialog;
  Info: UnicodeString;
  W, H, X, Y, ArtX: Integer;
begin
  // Справжній малюнок знака живе тут, а не в меню-барі: у меню-барі
  // вміщується лише триклітинний знак, а тут є місце на десять рядків.
  Desktop^.GetExtent(DesktopRect);
  W := 64;
  H := 31;
  X := DesktopRect.A.X + ((DesktopRect.B.X - DesktopRect.A.X) - W) div 2;
  Y := DesktopRect.A.Y + ((DesktopRect.B.Y - DesktopRect.A.Y) - H) div 2;
  if X < DesktopRect.A.X then
    X := DesktopRect.A.X;
  if Y < DesktopRect.A.Y then
    Y := DesktopRect.A.Y;

  R.Assign(X, Y, X + W, Y + H);
  Dialog := New(PDialog, Init(R, 'Про Vyshnia Terminal'));
  if Dialog = nil then
    Exit;

  // Малюнок центруємо: він — головне у цьому вікні.
  ArtX := 3 + ((W - 6) - 27) div 2;
  R.Assign(ArtX, 2, ArtX + 27, 21);
  if UseUnicodeMark then
    Dialog^.Insert(New(PStaticText, Init(R, UnicodeString(ABOUT_ART_UNICODE))))
  else
    Dialog^.Insert(New(PStaticText, Init(R, UnicodeString(ABOUT_ART))));

  Info :=
    'Інтерфейс: Vyshnia / Free Vision Unicode' + #13#10 +
    'Рушій: локальний Python/Laya API' + #13#10 +
    'Адреса: ' + UnicodeString(ApiUrl) + #13#10#13#10 +
    'Інтерфейс не тренує модель і не змінює ваги.';
  R.Assign(3, 22, W - 3, 27);
  Dialog^.Insert(New(PStaticText, Init(R, Info)));

  R.Assign((W - 12) div 2, H - 3, (W - 12) div 2 + 12, H - 1);
  Dialog^.Insert(New(PButton, Init(R, '~О~К', cmOK, bfDefault)));

  Desktop^.ExecView(Dialog);
  Dispose(Dialog, Done);

  FLastStatus := 'Vyshnia Terminal — локальна консоль Laya.';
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
      cmLayaAskFree: AskFree;
      cmLayaAbout: ShowAbout;
      cmLayaCopy: CopyAnswer;
      cmLayaRawJson: ShowRawJson;
      cmLayaSchema: ShowSchema;
      cmLayaStatus: ShowFullStatus;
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
  BrandMark := BRAND_MARK;
  if GetEnvironmentVariable('LAYATUI_ASCII') <> '' then
    UseUnicodeMark := False;
  I := 1;
  while I <= ParamCount do
  begin
    if (ParamStr(I) = '--url') and (I < ParamCount) then
    begin
      Inc(I);
      ApiUrl := ParamStr(I);
    end
    else if ParamStr(I) = '--ascii' then
    begin
      UseUnicodeMark := False;
    end
    else if ParamStr(I) = '--legacy-logo' then
      BrandMark := BRAND_MARK_LEGACY
    else if ParamStr(I) = '--help' then
    begin
      WriteLn('Usage: LayaTui [--url http://127.0.0.1:8765] [--ascii] [--legacy-logo]');
      WriteLn('');
      WriteLn('  --ascii   do not use non-ASCII glyphs in panels');
      WriteLn('  --legacy-logo  draw the previous brand mark "', BRAND_MARK_LEGACY,
        '" instead of the cherry-on-the-cake sign "', BRAND_MARK, '".');
      Halt(0);
    end;
    Inc(I);
  end;
  while (Length(ApiUrl) > 0) and (ApiUrl[Length(ApiUrl)] = '/') do
    Delete(ApiUrl, Length(ApiUrl), 1);

  { Один прапорець керує всіма не-ASCII гліфами: і знаком Vyshnia,
    і тире в панелях. Так відкат справді повний, а не частковий. }
  status.AsciiOnly := not UseUnicodeMark;
  schema_view.AsciiOnly := not UseUnicodeMark;
end;

begin
  ParseArguments;
  MyApp.Init;
  MyApp.Run;
  MyApp.Done;
end.
