program laya_tui;

{$mode objfpc}{$H+}
{$codepage utf8}

uses
  Classes, SysUtils, Crt, fphttpclient, fpjson, jsonparser
  {$IFDEF MSWINDOWS}, Windows{$ENDIF};

const
  DEFAULT_API_URL = 'http://127.0.0.1:8765';

var
  ApiUrl: string;
  Profiles: TStringList;
  LoadedProfiles: TStringList;
  SelectedIndex: Integer;
  BackendOnline: Boolean;
  BackendDevice: string;
  StatusText: string;

function FindData(Parent: TJSONData; const Key: string): TJSONData;
begin
  Result := nil;
  if (Parent <> nil) and (Parent.JSONType = jtObject) then
    Result := TJSONObject(Parent).Find(Key);
end;

function JsonText(Parent: TJSONData; const Key, DefaultValue: string): string;
var
  Value: TJSONData;
begin
  Value := FindData(Parent, Key);
  if (Value = nil) or (Value.JSONType = jtNull) then
    Exit(DefaultValue);
  Result := Value.AsString;
end;

function JsonNumber(Parent: TJSONData; const Key: string; DefaultValue: Double): Double;
var
  Value: TJSONData;
begin
  Value := FindData(Parent, Key);
  if (Value = nil) or (Value.JSONType <> jtNumber) then
    Exit(DefaultValue);
  Result := Value.AsFloat;
end;

function HttpGet(const Path: string): string;
var
  Client: TFPHTTPClient;
begin
  Client := TFPHTTPClient.Create(nil);
  try
    Client.ConnectTimeout := 5000;
    Client.IOTimeout := 300000;
    Client.AddHeader('Accept', 'application/json');
    Result := Client.Get(ApiUrl + Path);
  finally
    Client.Free;
  end;
end;

function HttpPost(const Path, Body: string): string;
var
  Client: TFPHTTPClient;
  BodyStream: TStringStream;
begin
  Client := TFPHTTPClient.Create(nil);
  BodyStream := TStringStream.Create(UTF8Encode(Body));
  try
    Client.ConnectTimeout := 5000;
    Client.IOTimeout := 1800000;
    Client.AddHeader('Accept', 'application/json');
    Client.AddHeader('Content-Type', 'application/json; charset=utf-8');
    Client.RequestBody := BodyStream;
    Result := Client.Post(ApiUrl + Path);
    Client.RequestBody := nil;
  finally
    Client.RequestBody := nil;
    BodyStream.Free;
    Client.Free;
  end;
end;

function ParseJson(const Raw: string): TJSONData;
begin
  Result := GetJSON(Raw);
end;

function SelectedProfile: string;
begin
  if (SelectedIndex < 0) or (SelectedIndex >= Profiles.Count) then
    Exit('');
  Result := Profiles[SelectedIndex];
end;

function SelectedIsLoaded: Boolean;
begin
  Result := (SelectedProfile <> '') and
    (LoadedProfiles.IndexOf(SelectedProfile) >= 0);
end;

procedure RefreshBackend;
var
  Data, Items: TJSONData;
  I: Integer;
begin
  BackendOnline := False;
  try
    Data := ParseJson(HttpGet('/health'));
    try
      Profiles.Clear;
      LoadedProfiles.Clear;

      Items := FindData(Data, 'profiles');
      if (Items <> nil) and (Items.JSONType = jtArray) then
        for I := 0 to TJSONArray(Items).Count - 1 do
          Profiles.Add(TJSONArray(Items).Items[I].AsString);

      Items := FindData(Data, 'loaded');
      if (Items <> nil) and (Items.JSONType = jtArray) then
        for I := 0 to TJSONArray(Items).Count - 1 do
          LoadedProfiles.Add(TJSONArray(Items).Items[I].AsString);

      BackendDevice := JsonText(Data, 'device', 'unknown');
      BackendOnline := True;
      if (SelectedIndex < 0) or (SelectedIndex >= Profiles.Count) then
        SelectedIndex := 0;
      StatusText := 'Зв’язок із локальним backend встановлено.';
    finally
      Data.Free;
    end;
  except
    on E: Exception do
    begin
      BackendOnline := False;
      Profiles.Clear;
      LoadedProfiles.Clear;
      BackendDevice := '—';
      StatusText := 'Backend недоступний: ' + E.Message;
    end;
  end;
end;

procedure DrawHeader;
begin
  TextColor(LightCyan);
  WriteLn('  +------------------------------------------------------------------------+');
  WriteLn('  |  L A Y A   /   L O C A L   M O D E L   C O N S O L E                  |');
  WriteLn('  +------------------------------------------------------------------------+');
  TextColor(White);
  WriteLn('  TUI-клієнт Free Pascal  |  API: ', ApiUrl);
end;

procedure DrawScreen;
var
  I: Integer;
  Mark: string;
begin
  ClrScr;
  DrawHeader;
  WriteLn;
  TextColor(Yellow);
  WriteLn('  СТАН BACKEND');
  TextColor(White);
  if BackendOnline then
    WriteLn('  ● online     device: ', BackendDevice)
  else
    WriteLn('  ○ offline    ', StatusText);
  if BackendOnline then
  begin
    if LoadedProfiles.Count = 0 then
      WriteLn('  Завантажена модель: немає')
    else
      WriteLn('  Завантажена модель: ', LoadedProfiles.CommaText);
  end;
  WriteLn;
  TextColor(Yellow);
  WriteLn('  ПРОФІЛІ МОДЕЛІ');
  TextColor(White);
  if Profiles.Count = 0 then
    WriteLn('  Профілі не отримано. Запусти Python backend.')
  else
    for I := 0 to Profiles.Count - 1 do
    begin
      if I = SelectedIndex then Mark := ' > ' else Mark := '   ';
      if LoadedProfiles.IndexOf(Profiles[I]) >= 0 then
        WriteLn(Mark, '[●] ', Profiles[I], '  (loaded)')
      else
        WriteLn(Mark, '[ ] ', Profiles[I]);
    end;
  WriteLn;
  TextColor(Yellow);
  WriteLn('  КЕРУВАННЯ');
  TextColor(White);
  WriteLn('  ↑ / ↓   вибір профілю');
  WriteLn('  Enter   завантажити вибраний профіль');
  WriteLn('  P       поставити запит моделі');
  WriteLn('  U       вивантажити вибраний профіль');
  WriteLn('  R       оновити стан backend');
  WriteLn('  H       довідка');
  WriteLn('  Q       вихід');
  WriteLn;
  TextColor(DarkGray);
  WriteLn('  ', StatusText);
  TextColor(White);
  WriteLn;
  Write('  Команда: ');
end;

procedure PauseForKey;
begin
  TextColor(DarkGray);
  WriteLn;
  Write('  Натисни будь-яку клавішу...');
  TextColor(White);
  ReadKey;
end;

procedure LoadSelectedProfile;
var
  Request: TJSONObject;
begin
  if not BackendOnline then
  begin
    StatusText := 'Спочатку запусти локальний Python backend.';
    Exit;
  end;
  if SelectedProfile = '' then
  begin
    StatusText := 'Немає доступного профілю.';
    Exit;
  end;
  try
    Request := TJSONObject.Create;
    try
      Request.Add('profile', SelectedProfile);
      HttpPost('/load', Request.AsJSON);
    finally
      Request.Free;
    end;
    RefreshBackend;
    StatusText := 'Профіль завантажено: ' + SelectedProfile;
  except
    on E: Exception do
      StatusText := 'Помилка завантаження: ' + E.Message;
  end;
end;

procedure UnloadSelectedProfile;
var
  Request: TJSONObject;
begin
  if not BackendOnline then
  begin
    StatusText := 'Backend недоступний.';
    Exit;
  end;
  if SelectedProfile = '' then
  begin
    StatusText := 'Не вибрано профіль.';
    Exit;
  end;
  try
    Request := TJSONObject.Create;
    try
      Request.Add('profile', SelectedProfile);
      HttpPost('/unload', Request.AsJSON);
    finally
      Request.Free;
    end;
    RefreshBackend;
    StatusText := 'Профіль вивантажено: ' + SelectedProfile;
  except
    on E: Exception do
      StatusText := 'Помилка вивантаження: ' + E.Message;
  end;
end;

procedure PrintProbabilities(const Title: string; Data: TJSONData);
var
  I: Integer;
  Value: TJSONData;
begin
  if (Data = nil) or (Data.JSONType <> jtObject) then
    Exit;
  WriteLn('  ', Title, ':');
  for I := 0 to TJSONObject(Data).Count - 1 do
  begin
    Value := TJSONObject(Data).Items[I];
    if Value.JSONType = jtNumber then
      WriteLn('    ', TJSONObject(Data).Names[I], ': ',
        FormatFloat('0.0%', Value.AsFloat));
  end;
end;

procedure PrintTaskAnswer(const Title: string; Answer: TJSONData);
var
  Probabilities: TJSONData;
  Choice: string;
  Confidence: Double;
begin
  if (Answer = nil) or (Answer.JSONType <> jtObject) then
  begin
    WriteLn('  ', Title, ': відповідь відсутня');
    Exit;
  end;
  Choice := JsonText(Answer, 'choice', 'невідомо');
  Confidence := JsonNumber(Answer, 'answer_confidence', -1);
  WriteLn('  ', Title, ': ', Choice);
  if Confidence >= 0 then
    WriteLn('    confidence: ', FormatFloat('0.0%', Confidence));
  Probabilities := FindData(Answer, 'probabilities');
  PrintProbabilities('розподіл імовірностей', Probabilities);
end;

procedure RunPrediction;
var
  UserText, Raw: string;
  SchemaResponse, Questions, ResponseData, Answers: TJSONData;
  Request: TJSONObject;
begin
  if not BackendOnline then
  begin
    StatusText := 'Backend недоступний.';
    Exit;
  end;
  if SelectedProfile = '' then
  begin
    StatusText := 'Спочатку вибери профіль.';
    Exit;
  end;
  if not SelectedIsLoaded then
  begin
    StatusText := 'Спочатку завантаж вибраний профіль клавішею Enter.';
    Exit;
  end;

  ClrScr;
  DrawHeader;
  WriteLn;
  TextColor(Yellow);
  WriteLn('  ЗАПИТ ДО МОДЕЛІ');
  TextColor(White);
  WriteLn('  Профіль: ', SelectedProfile);
  WriteLn('  Опиши технічну проблему. Порожній рядок скасовує запит.');
  WriteLn;
  Write('  > ');
  ReadLn(UserText);
  if Trim(UserText) = '' then
  begin
    StatusText := 'Запит скасовано.';
    Exit;
  end;

  try
    SchemaResponse := ParseJson(HttpGet('/schema'));
    try
      Questions := FindData(SchemaResponse, 'questions');
      if Questions = nil then
        raise Exception.Create('Backend не повернув canonical questions schema');

      Request := TJSONObject.Create;
      try
        Request.Add('profile', SelectedProfile);
        Request.Add('state', UserText);
        Request.Add('questions', ParseJson(Questions.AsJSON));
        Raw := HttpPost('/predict', Request.AsJSON);
      finally
        Request.Free;
      end;
    finally
      SchemaResponse.Free;
    end;

    ResponseData := ParseJson(Raw);
    try
      Answers := FindData(ResponseData, 'answers');
      ClrScr;
      DrawHeader;
      WriteLn;
      TextColor(Yellow);
      WriteLn('  РЕЗУЛЬТАТ');
      TextColor(White);
      WriteLn('  Профіль: ', SelectedProfile);
      WriteLn('  Маршрут: ', JsonText(FindData(ResponseData, 'routing'), 'model', '—'));
      WriteLn;
      PrintTaskAnswer('ПІДСИСТЕМА', FindData(Answers, 'domain'));
      WriteLn;
      PrintTaskAnswer('МЕХАНІЗМ ЗБОЮ', FindData(Answers, 'failure'));
      WriteLn;
      TextColor(DarkGray);
      WriteLn('  Це прогноз моделі, а не підтверджений діагноз.');
      TextColor(White);
    finally
      ResponseData.Free;
    end;
    StatusText := 'Прогноз завершено.';
    PauseForKey;
  except
    on E: Exception do
    begin
      StatusText := 'Помилка прогнозу: ' + E.Message;
      PauseForKey;
    end;
  end;
end;

procedure ShowHelp;
begin
  ClrScr;
  DrawHeader;
  WriteLn;
  WriteLn('  ПЕРША ВЕРСІЯ');
  WriteLn('  TUI є клієнтом до локального HTTP backend. Ваги моделі');
  WriteLn('  завантажує Python/Laya, а не Pascal-процес.');
  WriteLn;
  WriteLn('  Для запуску backend в іншому вікні PowerShell:');
  WriteLn('  python real_world\serving\serve_profiles.py --device cpu');
  WriteLn;
  WriteLn('  За замовчуванням використовується лише 127.0.0.1:8765.');
  WriteLn('  Віддалений доступ і мережеве прослуховування не підтримуються.');
  PauseForKey;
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
      WriteLn('Usage: laya-tui [--url http://127.0.0.1:8765]');
      Halt(0);
    end;
    Inc(I);
  end;
  while (Length(ApiUrl) > 0) and (ApiUrl[Length(ApiUrl)] = '/') do
    Delete(ApiUrl, Length(ApiUrl), 1);
end;

var
  Key: Char;
begin
  {$IFDEF MSWINDOWS}
  SetConsoleOutputCP(65001);
  SetConsoleCP(65001);
  {$ENDIF}
  ParseArguments;
  Profiles := TStringList.Create;
  LoadedProfiles := TStringList.Create;
  try
    SelectedIndex := 0;
    BackendOnline := False;
    BackendDevice := '—';
    StatusText := 'Підключення до локального backend...';
    RefreshBackend;

    repeat
      DrawScreen;
      Key := ReadKey;
      if Key = #0 then
      begin
        Key := ReadKey;
        case Key of
          #72: if SelectedIndex > 0 then Dec(SelectedIndex);
          #80: if SelectedIndex < Profiles.Count - 1 then Inc(SelectedIndex);
        end;
        Continue;
      end;

      case UpCase(Key) of
        #13, 'L': LoadSelectedProfile;
        'P': RunPrediction;
        'U': UnloadSelectedProfile;
        'R': RefreshBackend;
        'H': ShowHelp;
      end;
    until UpCase(Key) = 'Q';
  finally
    LoadedProfiles.Free;
    Profiles.Free;
    TextColor(White);
    TextBackground(Black);
    ClrScr;
  end;
end.
