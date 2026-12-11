program LayaTui;

{$mode objfpc}{$H+}
{$codepage utf8}

uses
  {$IFDEF UNIX}fpwidestring,{$ENDIF}
  Objects, UDrivers, UViews, UMenus, UDialogs, UApp, UMsgBox,
  Classes, SysUtils, fphttpclient, fpjson, jsonparser;

const
  DEFAULT_API_URL = 'http://127.0.0.1:8765';

  cmLayaRefresh = 1101;
  cmLayaLoad = 1102;
  cmLayaUnload = 1103;
  cmLayaAsk = 1104;
  cmLayaAbout = 1105;

type
  TLayaApp = object(TApplication)
    FProfiles: TStringList;
    FLoaded: TStringList;
    FProfileList: PListBox;
    FInfoView: PStaticText;
    FMainWindow: PWindow;
    FLastStatus: UnicodeString;
    FDevice: UnicodeString;
    FOnline: Boolean;
    constructor Init;
    destructor Done; virtual;
    procedure InitMenuBar; virtual;
    procedure InitStatusLine; virtual;
    procedure HandleEvent(var Event: TEvent); virtual;
    procedure BuildWorkspace;
    procedure RefreshBackend;
    procedure RebuildProfileList;
    procedure UpdateInfo;
    function SelectedProfile: UnicodeString;
    procedure LoadSelectedProfile;
    procedure UnloadSelectedProfile;
    procedure AskModel;
    procedure ShowTextDialog(const Title, TextValue: UnicodeString);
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

constructor TLayaApp.Init;
begin
  // Free Vision's inherited TObject.Init clears object data fields.
  // Initialize TLayaApp-owned fields only after the inherited constructor.
  inherited Init;
  FProfiles := TStringList.Create;
  FLoaded := TStringList.Create;
  FProfileList := nil;
  FInfoView := nil;
  FMainWindow := nil;
  FLastStatus := 'Початкове підключення до локального backend...';
  FDevice := '—';
  FOnline := False;
  BuildWorkspace;
  RefreshBackend;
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

  Items := NewSubMenu('~М~одель', hcNoContext,
    NewMenu(
      NewItem('~О~новити стан', '', kbF2, cmLayaRefresh, hcNoContext,
      NewItem('~З~авантажити профіль', '', kbF5, cmLayaLoad, hcNoContext,
      NewItem('~В~ивантажити профіль', '', kbF6, cmLayaUnload, hcNoContext,
      nil)))),
    NewSubMenu('~З~апит', hcNoContext,
      NewMenu(
        NewItem('~П~оставити запит', '', kbF3, cmLayaAsk, hcNoContext, nil)),
      NewSubMenu('~Д~овідка', hcNoContext,
        NewMenu(
          NewItem('~П~ро програму', '', kbNoKey, cmLayaAbout, hcNoContext,
          NewItem('~В~ихід', '', kbAltX, cmQuit, hcNoContext, nil))),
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
      NewStatusKey('~F5~ Завантажити', kbF5, cmLayaLoad,
      NewStatusKey('~F6~ Вивантажити', kbF6, cmLayaUnload,
      NewStatusKey('~Alt-X~ Вихід', kbAltX, cmQuit, nil))))),
      nil)));
end;

procedure TLayaApp.BuildWorkspace;
var
  R: Objects.TRect;
  Scroll: PScrollBar;
  List: PUnicodeStringCollection;
  I: Integer;
begin
  R.Assign(1, 1, 79, 22);
  FMainWindow := New(PWindow, Init(R, 'Laya — локальна консоль', 0));
  if FMainWindow = nil then
    Exit;
  Desktop^.Insert(FMainWindow);

  R.Assign(2, 2, 34, 3);
  FMainWindow^.Insert(New(PStaticText, Init(R, 'ПРОФІЛІ МОДЕЛІ')));

  R.Assign(34, 3, 35, 14);
  Scroll := New(PScrollBar, Init(R));
  R.Assign(2, 3, 34, 14);
  FProfileList := New(PListBox, Init(R, 1, Scroll));
  FMainWindow^.Insert(Scroll);
  FMainWindow^.Insert(FProfileList);

  R.Assign(37, 2, 74, 3);
  FMainWindow^.Insert(New(PStaticText, Init(R, 'СТАН І ВІДПОВІДЬ')));

  R.Assign(37, 3, 75, 14);
  FInfoView := New(PStaticText, Init(R, 'Backend ще не перевірено.'));
  FMainWindow^.Insert(FInfoView);

  R.Assign(2, 15, 20, 17);
  FMainWindow^.Insert(New(PButton, Init(R, '~З~авантажити', cmLayaLoad, bfNormal)));
  R.Assign(21, 15, 38, 17);
  FMainWindow^.Insert(New(PButton, Init(R, '~П~оставити запит', cmLayaAsk, bfNormal)));
  R.Assign(39, 15, 56, 17);
  FMainWindow^.Insert(New(PButton, Init(R, '~В~ивантажити', cmLayaUnload, bfNormal)));
  R.Assign(57, 15, 75, 17);
  FMainWindow^.Insert(New(PButton, Init(R, '~О~новити', cmLayaRefresh, bfNormal)));

  R.Assign(2, 18, 75, 19);
  FMainWindow^.Insert(New(PStaticText, Init(R,
    'Порада: вибери профіль зі списку, завантаж його та натисни «Поставити запит».')));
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
    if ContainsName(FLoaded, DisplayName) then
      DisplayName := DisplayName + '  [завантажено]';
    List^.AtInsert(I, DisplayName);
  end;

  FProfileList^.NewList(List);
  UpdateInfo;
end;

function TLayaApp.SelectedProfile: UnicodeString;
var
  Index: Integer;
begin
  Result := '';
  if FProfileList = nil then
    Exit;
  Index := FProfileList^.Focused;
  if (Index >= 0) and (Index < FProfiles.Count) then
    Result := UnicodeString(FProfiles[Index]);
end;

procedure TLayaApp.UpdateInfo;
var
  S: UnicodeString;
  I: Integer;
begin
  S := 'API: ' + UnicodeString(ApiUrl) + #13#10;
  if FOnline then
  begin
    S := S + 'Стан: ONLINE' + #13#10;
    S := S + 'Пристрій: ' + FDevice + #13#10;
  end
  else
    S := S + 'Стан: OFFLINE' + #13#10;

  S := S + 'Завантажено: ';
  if FLoaded.Count = 0 then
    S := S + 'немає'
  else
    for I := 0 to FLoaded.Count - 1 do
    begin
      if I > 0 then
        S := S + ', ';
      S := S + UnicodeString(FLoaded[I]);
    end;

  S := S + #13#10#13#10 + 'Остання дія:' + #13#10 + FLastStatus;
  if FInfoView <> nil then
  begin
    FInfoView^.Text := S;
    FInfoView^.DrawView;
  end;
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
      FOnline := True;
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

  RebuildProfileList;
  UpdateInfo;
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
    FLastStatus := 'Немає вибраного профілю.';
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
    FLastStatus := 'Спочатку вибери профіль.';
    UpdateInfo;
    Exit;
  end;

  if not ContainsName(FLoaded, Profile) then
  begin
    FLastStatus := 'Спочатку завантаж вибраний профіль клавішею Enter або F5.';
    UpdateInfo;
    ShowTextDialog('Потрібне завантаження профілю', FLastStatus);
    Exit;
  end;

  Query := '';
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
        Raw := HttpPost('/predict', UTF8String(UTF8Encode(Request.AsJSON)));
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
    UpdateInfo;

    Stage := 'відображення результату';
    ShowTextDialog('Результат прогнозу', ResultText);
  except
    on E: Exception do
    begin
      FLastStatus := 'Помилка прогнозу [' + Stage + ']: ' +
        UnicodeString(E.ClassName) + ': ' + UnicodeString(E.Message);
      UpdateInfo;
      ShowTextDialog('Помилка прогнозу', FLastStatus);
    end;
  end;
end;

procedure TLayaApp.ShowTextDialog(const Title, TextValue: UnicodeString);
var
  Bounds, TextBounds, ButtonBounds: Objects.TRect;
  Dialog: PDialog;
  TextView: PStaticText;
  OkButton: PButton;
  DialogWidth, DialogHeight: Integer;
begin
  { Use a direct Free Vision dialog instead of UMsgBox.MessageBox.
    UMsgBox.MessageBoxRectDlg unconditionally dereferences Params^, so
    passing nil (as this client previously did) raises EAccessViolation.
    The direct Unicode PStaticText path also preserves literal '%' values. }
  DialogWidth := Desktop^.Size.X - 4;
  if DialogWidth > 72 then
    DialogWidth := 72;
  if DialogWidth < 30 then
    DialogWidth := Desktop^.Size.X;

  DialogHeight := Desktop^.Size.Y - 4;
  if DialogHeight > 14 then
    DialogHeight := 14;
  if DialogHeight < 8 then
    DialogHeight := Desktop^.Size.Y;

  if (DialogWidth < 20) or (DialogHeight < 6) then
    Exit;

  Bounds.Assign(0, 0, DialogWidth, DialogHeight);
  Bounds.Move((Desktop^.Size.X - DialogWidth) div 2,
    (Desktop^.Size.Y - DialogHeight) div 2);
  Dialog := New(PDialog, Init(Bounds, Title));
  if Dialog = nil then
    Exit;

  TextBounds.Assign(2, 1, DialogWidth - 2, DialogHeight - 3);
  TextView := New(PStaticText, Init(TextBounds, TextValue));
  if TextView <> nil then
    Dialog^.Insert(TextView);

  ButtonBounds.Assign((DialogWidth - 12) div 2, DialogHeight - 3,
    (DialogWidth - 12) div 2 + 12, DialogHeight - 1);
  OkButton := New(PButton, Init(ButtonBounds, '~Г~аразд', cmOK, bfDefault));
  if OkButton <> nil then
    Dialog^.Insert(OkButton);

  ExecuteDialog(Dialog, nil);
end;

procedure TLayaApp.ShowAbout;
begin
  ShowTextDialog('Про програму',
    'Laya — локальна консоль моделей' + #13#10 +
    'Інтерфейс: Free Vision Unicode / Free Pascal' + #13#10 +
    'Backend: локальний Python/Laya API' + #13#10 +
    'Адреса: ' + UnicodeString(ApiUrl) + #13#10#13#10 +
    'Інтерфейс не тренує модель і не змінює ваги.');
end;

procedure TLayaApp.HandleEvent(var Event: TEvent);
begin
  inherited HandleEvent(Event);
  if Event.What = evCommand then
  begin
    case Event.Command of
      cmLayaRefresh: RefreshBackend;
      cmLayaLoad: LoadSelectedProfile;
      cmLayaUnload: UnloadSelectedProfile;
      cmLayaAsk: AskModel;
      cmLayaAbout: ShowAbout;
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
