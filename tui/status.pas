unit status;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Objects, UViews, UDialogs, UApp, Classes, SysUtils, fpjson;

function BuildHealthSummary(Health: TJSONData): UnicodeString;
procedure ShowProfileDetails(Health: TJSONData; const ProfileName: UnicodeString);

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
  case Value.JSONType of
    jtString: Result := UnicodeString(Value.AsString);
    jtBoolean:
      if Value.AsBoolean then Result := 'так' else Result := 'ні';
    jtNumber: Result := UnicodeString(Value.AsString);
    else Result := UnicodeString(Value.AsJSON);
  end;
end;

function ArrayNames(Value: TJSONData): UnicodeString;
var
  I: Integer;
begin
  Result := '';
  if Value = nil then Exit;
  if Value.JSONType = jtArray then
    for I := 0 to TJSONArray(Value).Count - 1 do
    begin
      if Result <> '' then Result := Result + ', ';
      Result := Result + UnicodeString(TJSONArray(Value).Items[I].AsString);
    end
  else if Value.JSONType = jtObject then
    for I := 0 to TJSONObject(Value).Count - 1 do
    begin
      if Result <> '' then Result := Result + ', ';
      Result := Result + UnicodeString(TJSONObject(Value).Names[I]);
    end;
end;

function ItemCount(Value: TJSONData): Integer;
begin
  Result := 0;
  if Value = nil then Exit;
  if Value.JSONType = jtArray then
    Result := TJSONArray(Value).Count
  else if Value.JSONType = jtObject then
    Result := TJSONObject(Value).Count;
end;

function BuildHealthSummary(Health: TJSONData): UnicodeString;
var
  Loaded, Registered, Profiles: TJSONData;
  RegisteredCount, ProfileCount: Integer;
  ErrorText: UnicodeString;
begin
  if (Health = nil) or (Health.JSONType <> jtObject) then
    Exit('Стан backend: NOT_VERIFIED (немає /health)');

  Loaded := FindField(Health, 'loaded');
  Registered := FindField(Health, 'registered');
  Profiles := FindField(Health, 'profiles');
  RegisteredCount := ItemCount(Registered);
  ProfileCount := ItemCount(Profiles);

  Result :=
    'Пристрій: ' + FieldText(Health, 'device', 'NOT_VERIFIED') +
    ' | у пам''яті: ' + IntToStr(ItemCount(Loaded)) + '/' +
    FieldText(Health, 'max_loaded', 'NOT_VERIFIED') + #13#10 +
    'Завантажено: ' + ArrayNames(Loaded) + #13#10 +
    'Типовий: ' + FieldText(Health, 'default_profile', 'NOT_VERIFIED') +
    ' | автозавантаження: ' + FieldText(Health, 'auto_load_default', 'NOT_VERIFIED') +
    ' | auto_task_detection: ' + FieldText(Health, 'auto_task_detection', 'NOT_VERIFIED') + #13#10 +
    'Зареєстровано (' + IntToStr(RegisteredCount) + '): ' + ArrayNames(Registered) +
    ' | profiles: ' + IntToStr(ProfileCount) + #13#10;

  ErrorText := FieldText(Health, 'load_error', '');
  if ErrorText = '' then
    Result := Result + 'load_error: —'
  else
    Result := Result + '!!! ПОМИЛКА ЗАВАНТАЖЕННЯ: ' + ErrorText + ' !!!';
end;

procedure AddLine(List: PUnicodeStringCollection; var Count: Integer;
  const Value: UnicodeString);
begin
  List^.AtInsert(Count, Value);
  Inc(Count);
end;

procedure AppendWrapped(List: PUnicodeStringCollection; var Count: Integer;
  const Value: UnicodeString; MaxWidth: Integer);
var
  Remaining, Line: UnicodeString;
  BreakAt: Integer;
begin
  Remaining := Value;
  if MaxWidth < 12 then MaxWidth := 12;
  if Remaining = '' then
  begin
    AddLine(List, Count, '');
    Exit;
  end;

  while Length(Remaining) > MaxWidth do
  begin
    BreakAt := MaxWidth;
    while (BreakAt > 1) and (Remaining[BreakAt] <> ' ') do
      Dec(BreakAt);
    if BreakAt <= 1 then BreakAt := MaxWidth;
    Line := Trim(Copy(Remaining, 1, BreakAt));
    AddLine(List, Count, Line);
    Delete(Remaining, 1, BreakAt);
    Remaining := TrimLeft(Remaining);
  end;
  AddLine(List, Count, Remaining);
end;

procedure ShowProfileDetails(Health: TJSONData; const ProfileName: UnicodeString);
var
  Details, ProfileData: TJSONData;
  R: Objects.TRect;
  Dialog: PDialog;
  Scroll: PScrollBar;
  ListBox: PListBox;
  List: PUnicodeStringCollection;
  Count, I: Integer;
  Name: UnicodeString;
begin
  Details := FindField(Health, 'profile_details');

  R.Assign(3, 1, 77, 23);
  Dialog := New(PDialog, Init(R, 'Метадані всіх профілів Laya'));
  if Dialog = nil then Exit;

  R.Assign(2, 2, 71, 3);
  Dialog^.Insert(New(PStaticText, Init(R,
    'Джерело: GET /health → profiles.yaml. Вибраний профіль позначено.')));

  R.Assign(72, 3, 73, 18);
  Scroll := New(PScrollBar, Init(R));
  R.Assign(2, 3, 72, 18);
  ListBox := New(PListBox, Init(R, 1, Scroll));
  Dialog^.Insert(Scroll);
  Dialog^.Insert(ListBox);

  List := New(PUnicodeStringCollection, Init(32, 12));
  if List <> nil then
  begin
    Count := 0;
    if (Details = nil) or (Details.JSONType <> jtObject) then
      AppendWrapped(List, Count,
        'NOT_VERIFIED: /health не повернув profile_details.', 66)
    else
      for I := 0 to TJSONObject(Details).Count - 1 do
      begin
        Name := UnicodeString(TJSONObject(Details).Names[I]);
        ProfileData := TJSONObject(Details).Items[I];
        if Name = ProfileName then
          AppendWrapped(List, Count, '=== ' + Name + ' [ВИБРАНИЙ] ===', 66)
        else
          AppendWrapped(List, Count, '=== ' + Name + ' ===', 66);
        AppendWrapped(List, Count, 'Джерело: ' +
          FieldText(ProfileData, 'source', 'NOT_VERIFIED'), 66);
        AppendWrapped(List, Count, 'Роль: ' +
          FieldText(ProfileData, 'role', 'NOT_VERIFIED'), 66);
        AppendWrapped(List, Count, 'Увімкнено: ' +
          FieldText(ProfileData, 'enabled', 'NOT_VERIFIED'), 66);
        AppendWrapped(List, Count, 'Опис:', 66);
        AppendWrapped(List, Count,
          FieldText(ProfileData, 'description', 'NOT_VERIFIED'), 66);
        AddLine(List, Count, '');
      end;
    ListBox^.NewList(List);
  end;

  R.Assign(29, 19, 45, 21);
  Dialog^.Insert(New(PButton, Init(R, '~З~акрити', cmOK, bfDefault)));
  Desktop^.ExecView(Dialog);
  Dispose(Dialog, Done);
end;

end.
