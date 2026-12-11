unit StatusView;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Classes, SysUtils, fpjson;

function BuildStatusLines(Health: TJSONData): TStringList;

implementation

procedure AddLine(Lines: TStringList; const Value: UnicodeString);
begin
  Lines.Add(UTF8Encode(Value));
end;

function FieldValue(Parent: TJSONData; const Key: string): TJSONData;
begin
  Result := nil;
  if (Parent <> nil) and (Parent.JSONType = jtObject) then
    Result := TJSONObject(Parent).Find(Key);
end;

function ValueText(Value: TJSONData): UnicodeString;
begin
  if Value = nil then
    Exit('NOT_VERIFIED');
  if Value.JSONType = jtNull then
    Exit('—');
  if Value.JSONType = jtString then
    Exit(UnicodeString(Value.AsString));
  if Value.JSONType = jtBoolean then
  begin
    if Value.AsBoolean then
      Exit('так');
    Exit('ні');
  end;
  Result := UnicodeString(Value.AsJSON);
end;

function FieldText(Health: TJSONData; const Key: string): UnicodeString;
begin
  Result := ValueText(FieldValue(Health, Key));
end;

function ArrayText(Value: TJSONData): UnicodeString;
var
  I: Integer;
begin
  if Value = nil then
    Exit('NOT_VERIFIED');
  if Value.JSONType <> jtArray then
    Exit(ValueText(Value));
  Result := '';
  for I := 0 to TJSONArray(Value).Count - 1 do
  begin
    if Result <> '' then
      Result := Result + ', ';
    Result := Result + UnicodeString(TJSONArray(Value).Items[I].AsString);
  end;
  if Result = '' then
    Result := '—';
end;

procedure AddProfileDetails(Lines: TStringList; Details: TJSONData);
var
  I: Integer;
  Name: string;
  Item: TJSONData;
begin
  AddLine(Lines, '');
  AddLine(Lines, 'МЕТАДАНІ ПРОФІЛІ (з profiles.yaml)');
  if Details = nil then
  begin
    AddLine(Lines, 'profile_details: NOT_VERIFIED');
    Exit;
  end;
  if Details.JSONType <> jtObject then
  begin
    AddLine(Lines, 'profile_details: неочікуваний формат — ' +
      UnicodeString(Details.AsJSON));
    Exit;
  end;

  for I := 0 to TJSONObject(Details).Count - 1 do
  begin
    Name := TJSONObject(Details).Names[I];
    Item := TJSONObject(Details).Items[I];
    AddLine(Lines, 'Профіль: ' + UnicodeString(Name));
    AddLine(Lines, '  source: ' + FieldText(Item, 'source'));
    AddLine(Lines, '  role: ' + FieldText(Item, 'role'));
    AddLine(Lines, '  description: ' + FieldText(Item, 'description'));
    AddLine(Lines, '  enabled: ' + FieldText(Item, 'enabled'));
  end;
end;

function BuildStatusLines(Health: TJSONData): TStringList;
var
  Loaded, Registered, Profiles, Details: TJSONData;
  LoadedCount, MaxLoaded: Integer;
begin
  Result := TStringList.Create;
  if (Health = nil) or (Health.JSONType <> jtObject) then
  begin
    AddLine(Result, 'GET /health: NOT_VERIFIED — немає коректного JSON-об’єкта.');
    Exit;
  end;

  Loaded := FieldValue(Health, 'loaded');
  Registered := FieldValue(Health, 'registered');
  Profiles := FieldValue(Health, 'profiles');
  Details := FieldValue(Health, 'profile_details');

  LoadedCount := 0;
  if (Loaded <> nil) and (Loaded.JSONType = jtArray) then
    LoadedCount := TJSONArray(Loaded).Count;
  MaxLoaded := 0;
  if FieldValue(Health, 'max_loaded') <> nil then
    MaxLoaded := FieldValue(Health, 'max_loaded').AsInteger;

  AddLine(Result, 'GET /health — ПОВНИЙ СТАН LAYA');
  AddLine(Result, 'Пристрій (device): ' + FieldText(Health, 'device'));
  AddLine(Result, 'У пам’яті (loaded): ' + IntToStr(LoadedCount) + ' / ' +
    IntToStr(MaxLoaded) + ' — ' + ArrayText(Loaded));
  AddLine(Result, 'Типовий профіль (default_profile): ' +
    FieldText(Health, 'default_profile'));
  AddLine(Result, 'Автозавантаження (auto_load_default): ' +
    FieldText(Health, 'auto_load_default'));
  AddLine(Result, 'Помилка (load_error): ' + FieldText(Health, 'load_error'));
  AddLine(Result, 'Зареєстровано (registered): ' + ArrayText(Registered));
  AddLine(Result, 'Профілі (profiles): ' + ArrayText(Profiles));
  AddLine(Result, 'Максимум у пам’яті (max_loaded): ' +
    FieldText(Health, 'max_loaded'));
  AddLine(Result, 'Автовизначення задачі (auto_task_detection): ' +
    FieldText(Health, 'auto_task_detection'));
  AddProfileDetails(Result, Details);

  AddLine(Result, '');
  AddLine(Result, 'ДІАГНОСТИКА — поля, яких API поки не віддає');
  AddLine(Result, 'server_version: NOT_VERIFIED');
  AddLine(Result, 'requests_total: NOT_VERIFIED');
  AddLine(Result, 'requests_failed: NOT_VERIFIED');
  AddLine(Result, 'last_response_ms: NOT_VERIFIED (час прогнозу показано в результаті)');
  AddLine(Result, 'profiles_yaml_path: NOT_VERIFIED');
end;

end.
