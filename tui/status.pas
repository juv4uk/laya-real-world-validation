unit status;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Objects, fpjson, SysUtils;

function BuildHealthRows(Health: TJSONData; MaxWidth: Integer): PUnicodeStringCollection;

implementation

function Field(Parent: TJSONData; const Name: string): TJSONData;
begin
  Result := nil;
  if (Parent <> nil) and (Parent.JSONType = jtObject) then
    Result := TJSONObject(Parent).Find(Name);
end;

function Scalar(Value: TJSONData): UnicodeString;
begin
  if Value = nil then
    Exit('NOT_VERIFIED');
  if Value.JSONType = jtNull then
    Exit('—');
  case Value.JSONType of
    jtString:
      Result := UnicodeString(Value.AsString);
    jtBoolean:
      if Value.AsBoolean then
        Result := 'так'
      else
        Result := 'ні';
  else
    Result := UnicodeString(Value.AsString);
  end;
end;

function CollectionText(Value: TJSONData): UnicodeString;
var
  I: Integer;
begin
  Result := '';
  if Value = nil then
    Exit('—');
  case Value.JSONType of
    jtArray:
      for I := 0 to TJSONArray(Value).Count - 1 do
      begin
        if Result <> '' then
          Result := Result + ', ';
        Result := Result + Scalar(TJSONArray(Value).Items[I]);
      end;
    jtObject:
      for I := 0 to TJSONObject(Value).Count - 1 do
      begin
        if Result <> '' then
          Result := Result + ', ';
        Result := Result + UnicodeString(TJSONObject(Value).Names[I]);
      end;
  else
    Result := Scalar(Value);
  end;
  if Result = '' then
    Result := '—';
end;

procedure AddWrapped(Items: PUnicodeStringCollection; var Count: Integer;
  const Value: UnicodeString; MaxWidth: Integer);
var
  Remaining, Line: UnicodeString;
  BreakAt: Integer;
begin
  Remaining := Value;
  if MaxWidth < 12 then
    MaxWidth := 12;
  if Remaining = '' then
  begin
    Items^.AtInsert(Count, '');
    Inc(Count);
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
    Items^.AtInsert(Count, Line);
    Inc(Count);
    Delete(Remaining, 1, BreakAt);
    while (Length(Remaining) > 0) and (Remaining[1] = ' ') do
      Delete(Remaining, 1, 1);
  end;
  Items^.AtInsert(Count, Remaining);
  Inc(Count);
end;

procedure AddField(Items: PUnicodeStringCollection; var Count: Integer;
  const Name: UnicodeString; Value: TJSONData; MaxWidth: Integer);
begin
  AddWrapped(Items, Count, Name + ': ' + Scalar(Value), MaxWidth);
end;

function BuildHealthRows(Health: TJSONData; MaxWidth: Integer): PUnicodeStringCollection;
var
  Items, Profile: TJSONData;
  I, Count: Integer;
  ProfileName: UnicodeString;
begin
  Result := New(PUnicodeStringCollection, Init(64, 16));
  if Result = nil then
    Exit;
  Count := 0;

  if Health = nil then
  begin
    AddWrapped(Result, Count, 'GET /health: дані ще не отримані.', MaxWidth);
    Exit;
  end;

  // Keep a non-empty load_error at the top of the persistent, scrollable panel.
  // It remains visible after status messages and other TUI actions change.
  Items := Field(Health, 'load_error');
  if (Items <> nil) and (Items.JSONType <> jtNull) and (Scalar(Items) <> '') then
    AddWrapped(Result, Count, '!!! load_error: ' + Scalar(Items), MaxWidth)
  else
    AddWrapped(Result, Count, 'load_error: —', MaxWidth);

  AddField(Result, Count, 'device', Field(Health, 'device'), MaxWidth);
  AddField(Result, Count, 'max_loaded', Field(Health, 'max_loaded'), MaxWidth);
  AddWrapped(Result, Count, 'loaded: ' + CollectionText(Field(Health, 'loaded')), MaxWidth);
  AddWrapped(Result, Count, 'registered: ' + CollectionText(Field(Health, 'registered')), MaxWidth);
  AddWrapped(Result, Count, 'profiles: ' + CollectionText(Field(Health, 'profiles')), MaxWidth);
  AddField(Result, Count, 'default_profile', Field(Health, 'default_profile'), MaxWidth);
  AddField(Result, Count, 'auto_load_default', Field(Health, 'auto_load_default'), MaxWidth);
  AddField(Result, Count, 'auto_task_detection', Field(Health, 'auto_task_detection'), MaxWidth);

  Items := Field(Health, 'profile_details');
  if (Items <> nil) and (Items.JSONType = jtObject) then
  begin
    AddWrapped(Result, Count, 'profile_details:', MaxWidth);
    for I := 0 to TJSONObject(Items).Count - 1 do
    begin
      ProfileName := UnicodeString(TJSONObject(Items).Names[I]);
      Profile := TJSONObject(Items).Items[I];
      AddWrapped(Result, Count, '  ' + ProfileName, MaxWidth);
      AddField(Result, Count, '    source', Field(Profile, 'source'), MaxWidth);
      AddField(Result, Count, '    role', Field(Profile, 'role'), MaxWidth);
      AddField(Result, Count, '    enabled', Field(Profile, 'enabled'), MaxWidth);
      AddField(Result, Count, '    description', Field(Profile, 'description'), MaxWidth);
    end;
  end;

  if Count = 0 then
    AddWrapped(Result, Count, 'GET /health: порожня відповідь.', MaxWidth);
end;

end.
