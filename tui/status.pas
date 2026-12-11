unit Status;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Classes, SysUtils, fpjson;

function BuildHealthSummary(Health: TJSONData; Online: Boolean): UnicodeString;
function BuildHealthDetails(Health: TJSONData; const ApiUrl,
  SelectedProfile, LastStatus: UnicodeString; Online: Boolean): TStringList;

implementation

procedure AppendWrappedLine(Lines: TStrings; const Value: string;
  MaxWidth: Integer);
var
  Remaining, Part, FirstPrefix, ContinuationPrefix, Prefix: string;
  IndentLength, BreakAt, AvailableWidth: Integer;
  FirstLine: Boolean;
begin
  if MaxWidth < 20 then
    MaxWidth := 20;
  IndentLength := Length(Value) - Length(TrimLeft(Value));
  FirstPrefix := Copy(Value, 1, IndentLength);
  ContinuationPrefix := StringOfChar(' ', IndentLength);
  Remaining := Copy(Value, IndentLength + 1, MaxInt);
  FirstLine := True;

  while True do
  begin
    if FirstLine then
      Prefix := FirstPrefix
    else
      Prefix := ContinuationPrefix;
    AvailableWidth := MaxWidth - Length(Prefix);
    if AvailableWidth < 1 then
      AvailableWidth := 1;
    if Length(Remaining) <= AvailableWidth then
    begin
      Lines.Add(Prefix + Remaining);
      Break;
    end;

    BreakAt := AvailableWidth;
    while (BreakAt > 1) and (Remaining[BreakAt] <> ' ') do
      Dec(BreakAt);
    if BreakAt <= 1 then
      BreakAt := AvailableWidth;

    Part := Copy(Remaining, 1, BreakAt);
    Lines.Add(Prefix + TrimRight(Part));
    Delete(Remaining, 1, BreakAt);
    Remaining := TrimLeft(Remaining);
    FirstLine := False;
  end;
end;

function FindData(Parent: TJSONData; const Key: string): TJSONData;
begin
  Result := nil;
  if (Parent <> nil) and (Parent.JSONType = jtObject) then
    Result := TJSONObject(Parent).Find(Key);
end;

function ValueText(Value: TJSONData): UnicodeString;
var
  I: Integer;
  Part: UnicodeString;
begin
  if (Value = nil) or (Value.JSONType = jtNull) then
    Exit('—');

  case Value.JSONType of
    jtBoolean:
      if Value.AsBoolean then
        Result := 'так'
      else
        Result := 'ні';
    jtString:
      if Value.AsString = '' then
        Result := '—'
      else
        Result := UnicodeString(Value.AsString);
    jtArray:
      begin
        Result := '';
        for I := 0 to TJSONArray(Value).Count - 1 do
        begin
          Part := ValueText(TJSONArray(Value).Items[I]);
          if Result <> '' then
            Result := Result + ', ';
          Result := Result + Part;
        end;
        if Result = '' then
          Result := '—';
      end;
    jtObject:
      Result := UnicodeString(Value.AsJSON);
  else
    Result := UnicodeString(Value.AsString);
  end;
end;

function ArrayCount(Value: TJSONData): Integer;
begin
  if (Value <> nil) and (Value.JSONType = jtArray) then
    Result := TJSONArray(Value).Count
  else
    Result := 0;
end;

function HealthValue(Health: TJSONData; const Key: string): UnicodeString;
begin
  Result := ValueText(FindData(Health, Key));
end;

function BuildHealthSummary(Health: TJSONData; Online: Boolean): UnicodeString;
var
  LoadedCount, ProfileCount: Integer;
  Loaded, Profiles: TJSONData;
  StateText: UnicodeString;
begin
  if not Online or (Health = nil) then
    Exit('Стан: OFFLINE' + #13#10 +
      'Очікується локальний backend.' + #13#10 +
      'Помилка: дані /health недоступні.');

  Loaded := FindData(Health, 'loaded');
  Profiles := FindData(Health, 'profiles');
  LoadedCount := ArrayCount(Loaded);
  ProfileCount := ArrayCount(Profiles);

  StateText := 'ONLINE';
  Result :=
    'Стан: ' + StateText + ' | Пристрій: ' + HealthValue(Health, 'device') + #13#10 +
    'У пам''яті: ' + UnicodeString(IntToStr(LoadedCount)) + ' / ' +
      HealthValue(Health, 'max_loaded') + ' | Зареєстровано: ' +
      HealthValue(Health, 'registered') + #13#10 +
    'Типовий: ' + HealthValue(Health, 'default_profile') +
      ' | Автозавантаж.: ' + HealthValue(Health, 'auto_load_default') + #13#10 +
    'Профілі: ' + UnicodeString(IntToStr(ProfileCount)) +
      ' | Auto task detection: ' + HealthValue(Health, 'auto_task_detection') + #13#10 +
    'Помилка: ' + HealthValue(Health, 'load_error');
end;

procedure AddField(Lines: TStrings; Health: TJSONData;
  const ApiName, Caption: UnicodeString);
begin
  Lines.Add(UTF8Encode(Caption + ': ' +
    HealthValue(Health, UTF8Encode(ApiName))));
end;

function BuildHealthDetails(Health: TJSONData; const ApiUrl,
  SelectedProfile, LastStatus: UnicodeString; Online: Boolean): TStringList;
var
  I: Integer;
  Profiles, Loaded, Details, Spec: TJSONData;
  ProfileName: UnicodeString;
  WrappedLines: TStringList;
begin
  Result := TStringList.Create;
  Result.Add('СТАН BACKEND LAYA');
  Result.Add('API: ' + UTF8Encode(ApiUrl));
  if Online then
    Result.Add('З’єднання: ONLINE')
  else
    Result.Add('З’єднання: OFFLINE');
  Result.Add('Остання дія: ' + UTF8Encode(LastStatus));
  Result.Add('Вибраний профіль у TUI: ' + UTF8Encode(SelectedProfile));
  Result.Add('');

  if Health = nil then
  begin
    Result.Add('GET /health: NOT_VERIFIED (backend недоступний)');
    Exit;
  end;

  Result.Add('ПОЛЯ GET /health');
  AddField(Result, Health, 'max_loaded', 'max_loaded');
  AddField(Result, Health, 'device', 'device');
  AddField(Result, Health, 'default_profile', 'default_profile');
  AddField(Result, Health, 'auto_load_default', 'auto_load_default');
  AddField(Result, Health, 'load_error', 'load_error');
  AddField(Result, Health, 'loaded', 'loaded');
  AddField(Result, Health, 'registered', 'registered');
  AddField(Result, Health, 'profiles', 'profiles');
  AddField(Result, Health, 'auto_task_detection', 'auto_task_detection');
  Result.Add('');

  Result.Add('PROFILE_DETAILS');
  Details := FindData(Health, 'profile_details');
  if (Details = nil) or (Details.JSONType <> jtObject) then
    Result.Add('profile_details: NOT_AVAILABLE')
  else
  begin
    for I := 0 to TJSONObject(Details).Count - 1 do
    begin
      ProfileName := UnicodeString(TJSONObject(Details).Names[I]);
      Spec := TJSONObject(Details).Items[I];
      Result.Add('[' + UTF8Encode(ProfileName) + ']');
      Result.Add('  source: ' + UTF8Encode(ValueText(FindData(Spec, 'source'))));
      Result.Add('  role: ' + UTF8Encode(ValueText(FindData(Spec, 'role'))));
      Result.Add('  description: ' +
        UTF8Encode(ValueText(FindData(Spec, 'description'))));
      Result.Add('  enabled: ' + UTF8Encode(ValueText(FindData(Spec, 'enabled'))));
    end;
  end;
  Result.Add('');

  Profiles := FindData(Health, 'profiles');
  Loaded := FindData(Health, 'loaded');
  Result.Add('КОНТЕКСТ');
  Result.Add('Увімкнених профілів у /health: ' +
    UTF8Encode(IntToStr(ArrayCount(Profiles))));
  Result.Add('Завантажених профілів: ' +
    UTF8Encode(IntToStr(ArrayCount(Loaded))));
  Result.Add('Діагностичні поля, яких немає у відповіді /health, тут не вигадуються.');

  WrappedLines := TStringList.Create;
  try
    for I := 0 to Result.Count - 1 do
      AppendWrappedLine(WrappedLines, Result[I], 68);
    Result.Assign(WrappedLines);
  finally
    WrappedLines.Free;
  end;
end;

end.
