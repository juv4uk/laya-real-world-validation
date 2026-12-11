unit status;

{ Повний прокручуваний перегляд GET /health і серверної діагностики. }

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Objects, UViews, UDialogs, SysUtils, fpjson;

var
  AsciiOnly: Boolean = False;

function HealthErrorText(Data: TJSONData): UnicodeString;
function HealthHasError(Data: TJSONData): Boolean;
function BuildHealthRows(Health: TJSONData; MaxWidth: Integer): PUnicodeStringCollection;
function CreateHealthDialog(Health: TJSONData): PDialog;

implementation

function DashText: UnicodeString;
begin
  if AsciiOnly then
    Result := '-'
  else
    Result := '—';
end;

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
    Exit(DashText);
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
    Exit('NOT_VERIFIED');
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
    Result := DashText;
end;

function HealthErrorText(Data: TJSONData): UnicodeString;
var
  Value: TJSONData;
begin
  Value := Field(Data, 'load_error');
  if (Value = nil) or (Value.JSONType = jtNull) then
    Exit('');
  Result := Scalar(Value);
end;

function HealthHasError(Data: TJSONData): Boolean;
begin
  Result := HealthErrorText(Data) <> '';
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
  Details, Profile: TJSONData;
  I, Count: Integer;
  ProfileName: UnicodeString;
  ErrorText: UnicodeString;
begin
  Result := New(PUnicodeStringCollection, Init(64, 16));
  if Result = nil then
    Exit;
  Count := 0;

  if Health = nil then
  begin
    AddWrapped(Result, Count, 'GET /health: дані не отримані.', MaxWidth);
    Exit;
  end;

  ErrorText := HealthErrorText(Health);
  if ErrorText <> '' then
    AddWrapped(Result, Count, '!!! load_error: ' + ErrorText, MaxWidth)
  else
    AddWrapped(Result, Count, 'load_error: ' + DashText, MaxWidth);

  AddField(Result, Count, 'device', Field(Health, 'device'), MaxWidth);
  AddField(Result, Count, 'max_loaded', Field(Health, 'max_loaded'), MaxWidth);
  AddWrapped(Result, Count, 'loaded: ' + CollectionText(Field(Health, 'loaded')), MaxWidth);
  AddWrapped(Result, Count, 'registered: ' + CollectionText(Field(Health, 'registered')), MaxWidth);
  AddWrapped(Result, Count, 'profiles: ' + CollectionText(Field(Health, 'profiles')), MaxWidth);
  AddField(Result, Count, 'default_profile', Field(Health, 'default_profile'), MaxWidth);
  AddField(Result, Count, 'auto_load_default', Field(Health, 'auto_load_default'), MaxWidth);
  AddField(Result, Count, 'auto_task_detection', Field(Health, 'auto_task_detection'), MaxWidth);

  Details := Field(Health, 'profile_details');
  if (Details <> nil) and (Details.JSONType = jtObject) then
  begin
    AddWrapped(Result, Count, '', MaxWidth);
    AddWrapped(Result, Count, 'profile_details:', MaxWidth);
    for I := 0 to TJSONObject(Details).Count - 1 do
    begin
      ProfileName := UnicodeString(TJSONObject(Details).Names[I]);
      Profile := TJSONObject(Details).Items[I];
      AddWrapped(Result, Count, '  ' + ProfileName, MaxWidth);
      AddField(Result, Count, '    source', Field(Profile, 'source'), MaxWidth);
      AddField(Result, Count, '    role', Field(Profile, 'role'), MaxWidth);
      AddField(Result, Count, '    enabled', Field(Profile, 'enabled'), MaxWidth);
      AddField(Result, Count, '    description', Field(Profile, 'description'), MaxWidth);
    end;
  end;

  AddWrapped(Result, Count, '', MaxWidth);
  AddWrapped(Result, Count, 'Діагностика сервера:', MaxWidth);
  AddField(Result, Count, 'server_version', Field(Health, 'server_version'), MaxWidth);
  AddField(Result, Count, 'requests_total', Field(Health, 'requests_total'), MaxWidth);
  AddField(Result, Count, 'requests_failed', Field(Health, 'requests_failed'), MaxWidth);
  AddField(Result, Count, 'last_response_ms', Field(Health, 'last_response_ms'), MaxWidth);
  AddField(Result, Count, 'config_path', Field(Health, 'config_path'), MaxWidth);
end;

function CreateHealthDialog(Health: TJSONData): PDialog;
var
  R: Objects.TRect;
  Dialog: PDialog;
  Scroll: PScrollBar;
  ListBox: PListBox;
  Items: PUnicodeStringCollection;
begin
  Result := nil;
  R.Assign(2, 1, 78, 22);
  Dialog := New(PDialog, Init(R, 'Повний стан Laya — GET /health'));
  if Dialog = nil then
    Exit;

  R.Assign(73, 3, 74, 19);
  Scroll := New(PScrollBar, Init(R));
  R.Assign(2, 3, 73, 19);
  ListBox := New(PListBox, Init(R, 1, Scroll));
  Dialog^.Insert(Scroll);
  Dialog^.Insert(ListBox);

  Items := BuildHealthRows(Health, 68);
  if Items <> nil then
    ListBox^.NewList(Items);

  R.Assign(31, 19, 45, 21);
  Dialog^.Insert(New(PButton, Init(R, '~З~акрити', cmCancel, bfDefault)));
  Result := Dialog;
end;

end.
