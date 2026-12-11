unit status;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  UViews, fpjson, SysUtils;

function BuildHealthLines(Health: TJSONData; const ApiUrl, LastStatus: UnicodeString;
  Online: Boolean): PUnicodeStringCollection;
function BuildLoadErrorText(Health: TJSONData; Online: Boolean): UnicodeString;
function BuildProfileDetailLines(Health: TJSONData): PUnicodeStringCollection;

implementation

function JsonField(Parent: TJSONData; const Name: string): TJSONData;
begin
  Result := nil;
  if (Parent <> nil) and (Parent.JSONType = jtObject) then
    Result := TJSONObject(Parent).Find(Name);
end;

function JsonDisplay(Value: TJSONData; const Missing: UnicodeString): UnicodeString;
var
  I: Integer;
begin
  if Value = nil then
    Exit(Missing);
  if Value.JSONType = jtNull then
    Exit('—');
  if Value.JSONType = jtString then
    Exit(UnicodeString(Value.AsString));
  if Value.JSONType = jtArray then
  begin
    Result := '';
    for I := 0 to TJSONArray(Value).Count - 1 do
    begin
      if Result <> '' then
        Result := Result + ', ';
      Result := Result + JsonDisplay(TJSONArray(Value).Items[I], '—');
    end;
    if Result = '' then
      Result := '—';
    Exit;
  end;
  Result := UnicodeString(Value.AsJSON);
end;

function BoolDisplay(Value: TJSONData; const Missing: UnicodeString): UnicodeString;
begin
  if Value = nil then
    Exit(Missing);
  if Value.JSONType = jtBoolean then
  begin
    if Value.AsBoolean then
      Exit('так');
    Exit('ні');
  end;
  Result := JsonDisplay(Value, Missing);
end;

procedure AddLine(Items: PUnicodeStringCollection; var Count: Integer;
  const Value: UnicodeString);
begin
  Items^.AtInsert(Count, Value);
  Inc(Count);
end;

procedure AddWrappedLine(Items: PUnicodeStringCollection; var Count: Integer;
  const Value: UnicodeString; MaxWidth: Integer);
var
  Remaining, Part: UnicodeString;
  BreakAt: Integer;
begin
  Remaining := Value;
  if MaxWidth < 16 then
    MaxWidth := 16;
  if Remaining = '' then
  begin
    AddLine(Items, Count, '');
    Exit;
  end;

  while Length(Remaining) > MaxWidth do
  begin
    BreakAt := MaxWidth;
    while (BreakAt > 1) and (Remaining[BreakAt] <> ' ') do
      Dec(BreakAt);
    if BreakAt <= 1 then
      BreakAt := MaxWidth;
    Part := Copy(Remaining, 1, BreakAt);
    while (Length(Part) > 0) and (Part[Length(Part)] = ' ') do
      Delete(Part, Length(Part), 1);
    AddLine(Items, Count, Part);
    Delete(Remaining, 1, BreakAt);
    while (Length(Remaining) > 0) and (Remaining[1] = ' ') do
      Delete(Remaining, 1, 1);
  end;
  AddLine(Items, Count, Remaining);
end;

function ArrayCount(Value: TJSONData): Integer;
begin
  if (Value <> nil) and (Value.JSONType = jtArray) then
    Exit(TJSONArray(Value).Count);
  Result := 0;
end;

function BuildLoadErrorText(Health: TJSONData; Online: Boolean): UnicodeString;
var
  ErrorValue: TJSONData;
  ErrorText: UnicodeString;
  I: Integer;
begin
  if not Online then
    Exit('Помилка завантаження: NOT_AVAILABLE (backend offline)');
  ErrorValue := JsonField(Health, 'load_error');
  ErrorText := JsonDisplay(ErrorValue, '—');
  if (ErrorValue = nil) or (ErrorValue.JSONType = jtNull) or
    (ErrorText = '') or (ErrorText = '—') then
    Exit('Помилка завантаження: —');
  Result := '!!! ПОМИЛКА ЗАВАНТАЖЕННЯ: ' + ErrorText;
  if Length(Result) > 72 then
  begin
    I := 72;
    while (I > 20) and (Result[I] <> ' ') do
      Dec(I);
    if I > 20 then
    begin
      Delete(Result, I, 1);
      Insert(#13#10, Result, I);
    end;
  end;
end;

function BuildHealthLines(Health: TJSONData; const ApiUrl, LastStatus: UnicodeString;
  Online: Boolean): PUnicodeStringCollection;
var
  Items: PUnicodeStringCollection;
  Loaded, Registered, Profiles, MaxLoaded, DefaultProfile: TJSONData;
  AutoLoad, AutoTask: TJSONData;
  Count, LoadedCount, MaxCount: Integer;
  Line: UnicodeString;
begin
  Items := New(PUnicodeStringCollection, Init(16, 8));
  if Items = nil then
    Exit(nil);
  Count := 0;

  if Online then
    AddWrappedLine(Items, Count, 'API: ' + ApiUrl + ' | ONLINE', 58)
  else
    AddWrappedLine(Items, Count, 'API: ' + ApiUrl + ' | OFFLINE', 58);

  if not Online then
  begin
    AddLine(Items, Count, 'Пристрій: NOT_AVAILABLE');
    AddLine(Items, Count, 'Ліміт завантаження: NOT_AVAILABLE');
    AddLine(Items, Count, 'Типовий профіль: NOT_AVAILABLE');
    AddLine(Items, Count, 'Автозавантаження: NOT_AVAILABLE');
    AddLine(Items, Count, 'Автовизначення завдання: NOT_AVAILABLE');
    AddLine(Items, Count, 'Завантажено: NOT_AVAILABLE');
    AddLine(Items, Count, 'Зареєстровано: NOT_AVAILABLE');
    AddLine(Items, Count, 'Профілі: NOT_AVAILABLE');
  end
  else
  begin
    Loaded := JsonField(Health, 'loaded');
    Registered := JsonField(Health, 'registered');
    Profiles := JsonField(Health, 'profiles');
    MaxLoaded := JsonField(Health, 'max_loaded');
    DefaultProfile := JsonField(Health, 'default_profile');
    AutoLoad := JsonField(Health, 'auto_load_default');
    AutoTask := JsonField(Health, 'auto_task_detection');

    AddWrappedLine(Items, Count,
      'Пристрій: ' + JsonDisplay(JsonField(Health, 'device'), 'NOT_AVAILABLE'), 58);

    LoadedCount := ArrayCount(Loaded);
    MaxCount := -1;
    if (MaxLoaded <> nil) and (MaxLoaded.JSONType = jtNumber) then
      MaxCount := MaxLoaded.AsInteger;
    if MaxCount >= 0 then
      Line := 'У пам''яті: ' + IntToStr(LoadedCount) + ' / ' + IntToStr(MaxCount)
    else
      Line := 'У пам''яті: ' + IntToStr(LoadedCount) + ' / ' +
        JsonDisplay(MaxLoaded, 'NOT_AVAILABLE');
    AddWrappedLine(Items, Count, Line, 58);

    AddWrappedLine(Items, Count,
      'Типовий профіль: ' + JsonDisplay(DefaultProfile, 'NOT_AVAILABLE'), 58);
    AddWrappedLine(Items, Count,
      'Автозавантаження: ' + BoolDisplay(AutoLoad, 'NOT_AVAILABLE') +
      ' | Автовизначення завдання: ' + BoolDisplay(AutoTask, 'NOT_AVAILABLE'), 58);

    AddWrappedLine(Items, Count,
      'Зареєстровано: ' + JsonDisplay(Registered, 'NOT_AVAILABLE'), 58);
    AddWrappedLine(Items, Count,
      'Завантажено: ' + JsonDisplay(Loaded, 'NOT_AVAILABLE'), 58);
    AddWrappedLine(Items, Count,
      'Профілі: ' + JsonDisplay(Profiles, 'NOT_AVAILABLE'), 58);
  end;

  AddWrappedLine(Items, Count, BuildLoadErrorText(Health, Online), 58);
  if LastStatus <> '' then
    AddWrappedLine(Items, Count, 'Операція: ' + LastStatus, 58);
  Result := Items;
end;

function BuildProfileDetailLines(Health: TJSONData): PUnicodeStringCollection;
var
  Items: PUnicodeStringCollection;
  Details, Profile: TJSONData;
  I: Integer;
  Name, FieldName: string;
  Fields: array[0..3] of string;
  Count: Integer;
begin
  Items := New(PUnicodeStringCollection, Init(32, 16));
  if Items = nil then
    Exit(nil);
  Count := 0;
  Details := JsonField(Health, 'profile_details');
  if (Details = nil) or (Details.JSONType <> jtObject) then
  begin
    AddLine(Items, Count, 'profile_details: NOT_AVAILABLE');
    Exit(Items);
  end;

  Fields[0] := 'source';
  Fields[1] := 'role';
  Fields[2] := 'description';
  Fields[3] := 'enabled';

  for I := 0 to TJSONObject(Details).Count - 1 do
  begin
    Name := TJSONObject(Details).Names[I];
    Profile := TJSONObject(Details).Items[I];
    AddLine(Items, Count, 'ПРОФІЛЬ: ' + UnicodeString(Name));
    for FieldName in Fields do
      if JsonField(Profile, FieldName) <> nil then
        AddWrappedLine(Items, Count,
          UnicodeString(FieldName) + ': ' +
          JsonDisplay(JsonField(Profile, FieldName), 'NOT_AVAILABLE'), 58)
      else
        AddLine(Items, Count, UnicodeString(FieldName) + ': NOT_AVAILABLE');
    AddLine(Items, Count, '');
  end;
  Result := Items;
end;

end.
