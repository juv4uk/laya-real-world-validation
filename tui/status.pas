unit status;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Classes, SysUtils, fpjson;

function FormatHealthPanel(Health: TJSONData): UnicodeString;
function FormatHealthDetails(Health: TJSONData): UnicodeString;

implementation

function FindField(Parent: TJSONData; const Key: string): TJSONData;
begin
  Result := nil;
  if (Parent <> nil) and (Parent.JSONType = jtObject) then
    Result := TJSONObject(Parent).Find(Key);
end;

function FieldText(Parent: TJSONData; const Key: string;
  const DefaultValue: UnicodeString): UnicodeString;
var
  Value: TJSONData;
begin
  Value := FindField(Parent, Key);
  if (Value = nil) or (Value.JSONType = jtNull) then
    Exit(DefaultValue);
  if Value.JSONType = jtBoolean then
  begin
    if Value.AsBoolean then
      Exit('так')
    else
      Exit('ні');
  end;
  if Value.JSONType in [jtString, jtNumber] then
    Exit(UnicodeString(Value.AsString));
  Result := UnicodeString(Value.AsJSON);
end;

function ArrayCountText(Value: TJSONData): UnicodeString;
begin
  if Value = nil then
    Exit('недоступно');
  if Value.JSONType = jtArray then
    Exit(IntToStr(TJSONArray(Value).Count));
  if Value.JSONType = jtNumber then
    Exit(UnicodeString(Value.AsString));
  Result := UnicodeString(Value.AsString);
end;

function ArrayNames(Value: TJSONData; Limit: Integer): UnicodeString;
var
  I, N: Integer;
  Part: UnicodeString;
begin
  Result := '';
  if (Value = nil) or (Value.JSONType <> jtArray) then
    Exit;
  N := TJSONArray(Value).Count;
  for I := 0 to N - 1 do
  begin
    if (Limit > 0) and (I >= Limit) then
    begin
      Result := Result + ', …';
      Break;
    end;
    Part := UnicodeString(TJSONArray(Value).Items[I].AsString);
    if Result <> '' then
      Result := Result + ', ';
    Result := Result + Part;
  end;
  if Result = '' then
    Result := '—';
end;

function ShortText(const Value: UnicodeString; MaxLength: Integer): UnicodeString;
begin
  Result := Value;
  if (MaxLength > 3) and (Length(Result) > MaxLength) then
    Result := Copy(Result, 1, MaxLength - 3) + '...';
end;

function FormatHealthPanel(Health: TJSONData): UnicodeString;
var
  Loaded, Registered, Profiles: TJSONData;
  LoadedCount, MaxLoaded, LoadError: UnicodeString;
begin
  if (Health = nil) or (Health.JSONType <> jtObject) then
    Exit('Стан /health недоступний.');

  Loaded := FindField(Health, 'loaded');
  Registered := FindField(Health, 'registered');
  Profiles := FindField(Health, 'profiles');
  LoadedCount := ArrayCountText(Loaded);
  if (Loaded <> nil) and (Loaded.JSONType = jtArray) then
    LoadedCount := IntToStr(TJSONArray(Loaded).Count);
  MaxLoaded := FieldText(Health, 'max_loaded', '?');
  LoadError := FieldText(Health, 'load_error', '');

  Result :=
    'Пристрій: ' + FieldText(Health, 'device', 'невідомо') +
      ' | У пам''яті: ' + LoadedCount + '/' + MaxLoaded + #13#10 +
    'Типовий профіль: ' + FieldText(Health, 'default_profile', '—') + #13#10 +
    'Автозавантаження: ' + FieldText(Health, 'auto_load_default', '—') +
      ' | Зареєстровано: ' + ArrayCountText(Registered) + #13#10 +
    'Профілі: ' + ArrayCountText(Profiles) +
      ' | Завантажено: ' + ShortText(ArrayNames(Loaded, 2), 38) + #13#10;
  if LoadError <> '' then
    Result := Result + '!!! load_error: ' + ShortText(LoadError, 58)
  else
    Result := Result + 'load_error: —';
end;

function FormatHealthDetails(Health: TJSONData): UnicodeString;
var
  Loaded, Registered, Profiles, Details, Entry: TJSONData;
  I: Integer;
  ProfileName: UnicodeString;
begin
  if (Health = nil) or (Health.JSONType <> jtObject) then
    Exit('Стан /health недоступний.');

  Loaded := FindField(Health, 'loaded');
  Registered := FindField(Health, 'registered');
  Profiles := FindField(Health, 'profiles');
  Details := FindField(Health, 'profile_details');

  Result :=
    'GET /health' + #13#10 +
    'device: ' + FieldText(Health, 'device', 'NOT_VERIFIED') + #13#10 +
    'max_loaded: ' + FieldText(Health, 'max_loaded', 'NOT_VERIFIED') + #13#10 +
    'default_profile: ' + FieldText(Health, 'default_profile', 'NOT_VERIFIED') + #13#10 +
    'auto_load_default: ' + FieldText(Health, 'auto_load_default', 'NOT_VERIFIED') + #13#10 +
    'load_error: ' + FieldText(Health, 'load_error', 'NOT_VERIFIED') + #13#10 +
    'loaded (' + ArrayCountText(Loaded) + '): ' + ArrayNames(Loaded, 0) + #13#10 +
    'registered (' + ArrayCountText(Registered) + '): ' + ArrayNames(Registered, 0) + #13#10 +
    'profiles (' + ArrayCountText(Profiles) + '): ' + ArrayNames(Profiles, 0) + #13#10 +
    'auto_task_detection: ' + FieldText(Health, 'auto_task_detection', 'NOT_VERIFIED') + #13#10#13#10 +
    'profile_details:';

  if (Details = nil) or (Details.JSONType <> jtObject) then
  begin
    Result := Result + #13#10 + '  NOT_VERIFIED: backend ще не віддає profile_details.';
    Exit;
  end;

  for I := 0 to TJSONObject(Details).Count - 1 do
  begin
    ProfileName := UnicodeString(TJSONObject(Details).Names[I]);
    Entry := TJSONObject(Details).Items[I];
    Result := Result + #13#10 + ProfileName +
      ' | source: ' + FieldText(Entry, 'source', '—') +
      ' | role: ' + FieldText(Entry, 'role', '—') +
      ' | enabled: ' + FieldText(Entry, 'enabled', '—') +
      #13#10 + '  description: ' + FieldText(Entry, 'description', '—');
  end;
end;

end.
