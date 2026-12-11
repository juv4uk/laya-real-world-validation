unit LayaStatus;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  fpjson, UViews;


function JsonText(Parent: TJSONData; const Key: string;
  const DefaultValue: UnicodeString): UnicodeString;
var
  Value: TJSONData;
begin
  Value := JsonField(Parent, Key);
  if Value = nil then
    Exit(DefaultValue);
  if Value.JSONType = jtNull then
    Exit(DefaultValue);
  if Value.JSONType = jtString then
    Exit(UnicodeString(Value.AsString));
  Result := UnicodeString(Value.AsJSON);
end;

function JsonBool(Parent: TJSONData; const Key: string;
  const DefaultValue: Boolean): UnicodeString;
var
  Value: TJSONData;
begin
  Value := JsonField(Parent, Key);
  if Value = nil then
  begin
    if DefaultValue then Exit('так') else Exit('ні');
  end;
  if Value.JSONType = jtBoolean then
  begin
    if Value.AsBoolean then Exit('так') else Exit('ні');
  end;
  Result := UnicodeString(Value.AsJSON);
end;

function JsonCount(Parent: TJSONData; const Key: string): Integer;
var
  Value: TJSONData;
begin
  Result := 0;
  Value := JsonField(Parent, Key);
  if Value = nil then Exit;
  if Value.JSONType = jtArray then
    Result := TJSONArray(Value).Count
  else if Value.JSONType = jtObject then
    Result := TJSONObject(Value).Count;
end;

function JsonArraySummary(Parent: TJSONData; const Key: string): UnicodeString;
var
  Value: TJSONData;
  I: Integer;
begin
  Result := '';
  Value := JsonField(Parent, Key);
  if Value = nil then
  begin
    Result := '—';
    Exit;
  end;
  if Value.JSONType <> jtArray then
  begin
    Result := UnicodeString(Value.AsJSON);
    Exit;
  end;
  for I := 0 to TJSONArray(Value).Count - 1 do
  begin
    if Result <> '' then
      Result := Result + ', ';
    Result := Result + UnicodeString(TJSONArray(Value).Items[I].AsString);
  end;
  if Result = '' then
    Result := '—';
end;

procedure PopulateHealthPanel(ListBox: PListBox; Health: TJSONData;
  const LastStatus: UnicodeString; MaxWidth: Integer);
var
  Lines: PUnicodeStringCollection;
  Count: Integer;
  ErrorText: UnicodeString;
begin
  if ListBox = nil then Exit;
  Lines := New(PUnicodeStringCollection, Init(32, 16));
  if Lines = nil then Exit;
  Count := 0;
  if MaxWidth < 16 then MaxWidth := 16;

  if Health = nil then
  begin
    AddLine(Lines, Count, 'Backend: OFFLINE');
    AddLine(Lines, Count, 'Натисни F2 для повторної перевірки.');
  end
  else
  begin
    // Put a non-empty error at the very top so it remains visible after every refresh.
    ErrorText := JsonText(Health, 'load_error', '—');
    if (ErrorText <> '') and (ErrorText <> '—') then
      AddWrappedStatus(Lines, Count, '!!! load_error: ', ErrorText, MaxWidth)
    else
      AddLine(Lines, Count, 'load_error: —');

    AddWrappedStatus(Lines, Count, 'device: ',
      JsonText(Health, 'device', 'NOT_VERIFIED'), MaxWidth);
    AddLine(Lines, Count, 'max_loaded: ' +
      JsonText(Health, 'max_loaded', 'NOT_VERIFIED'));
    AddWrappedStatus(Lines, Count, 'default_profile: ',
      JsonText(Health, 'default_profile', 'NOT_VERIFIED'), MaxWidth);
    AddLine(Lines, Count, 'auto_load_default: ' +
      JsonText(Health, 'auto_load_default', 'NOT_VERIFIED'));
    AddLine(Lines, Count, 'auto_task_detection: ' +
      JsonText(Health, 'auto_task_detection', 'NOT_VERIFIED'));
    AddWrappedStatus(Lines, Count, 'loaded: ',
      JsonArraySummary(Health, 'loaded'), MaxWidth);
    AddWrappedStatus(Lines, Count, 'registered: ',
      JsonArraySummary(Health, 'registered'), MaxWidth);
    AddWrappedStatus(Lines, Count, 'profiles: ',
      JsonArraySummary(Health, 'profiles'), MaxWidth);
  end;
  AddWrappedStatus(Lines, Count, 'Статус TUI: ', LastStatus, MaxWidth);
  ListBox^.NewList(Lines);
  ListBox^.FocusItemNum(0);
  ListBox^.DrawView;
end;

procedure AddLine(List: PUnicodeStringCollection; var Count: Integer;
  const Value: UnicodeString);
begin
  List^.AtInsert(Count, Value);
  Inc(Count);
end;

procedure AddWrappedStatus(List: PUnicodeStringCollection; var Count: Integer;
  const Prefix, Value: UnicodeString; MaxWidth: Integer);
var
  Remaining, Part: UnicodeString;
  BreakAt, Available: Integer;
begin
  Remaining := Value;
  Available := MaxWidth - Length(Prefix);
  if Available < 10 then Available := 10;
  if Remaining = '' then
  begin
    AddLine(List, Count, Prefix);
    Exit;
  end;
  while Length(Remaining) > Available do
  begin
    BreakAt := Available;
    while (BreakAt > 1) and (Remaining[BreakAt] <> ' ') do
      Dec(BreakAt);
    if BreakAt <= 1 then BreakAt := Available;
    Part := Copy(Remaining, 1, BreakAt);
    AddLine(List, Count, Prefix + Part);
    Delete(Remaining, 1, BreakAt);
    while (Length(Remaining) > 0) and (Remaining[1] = ' ') do
      Delete(Remaining, 1, 1);
  end;
  AddLine(List, Count, Prefix + Remaining);
end;

procedure PopulateHealthPanel(ListBox: PListBox; Health: TJSONData;
  const LastStatus: UnicodeString; MaxWidth: Integer);
procedure ShowHealthDetails(Health: TJSONData;
  const SelectedProfile: UnicodeString);

implementation

uses
  Objects, UViews, UDialogs, UMenus, Classes, SysUtils;

function JsonField(Parent: TJSONData; const Key: string): TJSONData;
begin
  Result := nil;
  if (Parent <> nil) and (Parent.JSONType = jtObject) then
    Result := TJSONObject(Parent).Find(Key);
end;


procedure AddArrayLines(List: PUnicodeStringCollection; var Count: Integer;
  const Title: UnicodeString; Value: TJSONData);
var
  I: Integer;
begin
  if Value = nil then
  begin
    AddLine(List, Count, Title + ': NOT_VERIFIED');
    Exit;
  end;
  if Value.JSONType <> jtArray then
  begin
    AddLine(List, Count, Title + ': ' + UnicodeString(Value.AsJSON));
    Exit;
  end;
  if TJSONArray(Value).Count = 0 then
  begin
    AddLine(List, Count, Title + ': —');
    Exit;
  end;
  AddLine(List, Count, Title + ':');
  for I := 0 to TJSONArray(Value).Count - 1 do
    AddLine(List, Count, '  - ' +
      UnicodeString(TJSONArray(Value).Items[I].AsString));
end;

procedure AddProfileDetails(List: PUnicodeStringCollection; var Count: Integer;
  Details: TJSONData; const SelectedProfile: UnicodeString);
var
  I: Integer;
  Name, Prefix: UnicodeString;
  Spec: TJSONData;
begin
  if (Details = nil) or (Details.JSONType <> jtObject) then
  begin
    AddLine(List, Count, 'profile_details: NOT_VERIFIED');
    Exit;
  end;
  AddLine(List, Count, 'profile_details:');
  for I := 0 to TJSONObject(Details).Count - 1 do
  begin
    Name := UnicodeString(TJSONObject(Details).Names[I]);
    Spec := TJSONObject(Details).Items[I];
    Prefix := '  ' + Name;
    if Name = SelectedProfile then
      Prefix := Prefix + '  <ОБРАНО>';
    AddLine(List, Count, Prefix);
    AddLine(List, Count, '    source: ' + JsonText(Spec, 'source', 'NOT_VERIFIED'));
    AddLine(List, Count, '    role: ' + JsonText(Spec, 'role', 'NOT_VERIFIED'));
    AddLine(List, Count, '    enabled: ' + JsonText(Spec, 'enabled', 'NOT_VERIFIED'));
    AddLine(List, Count, '    description: ' +
      JsonText(Spec, 'description', 'NOT_VERIFIED'));
  end;
end;

procedure ShowHealthDetails(Health: TJSONData;
  const SelectedProfile: UnicodeString);
var
  ScreenRect, R: Objects.TRect;
  Dialog: PDialog;
  Scroll: PScrollBar;
  ListBox: PListBox;
  Lines: PUnicodeStringCollection;
  Count: Integer;
  Value: TJSONData;
  DialogWidth, DialogHeight: Integer;
begin
  if Health = nil then Exit;
  Desktop^.GetExtent(ScreenRect);
  DialogWidth := ScreenRect.B.X - ScreenRect.A.X - 4;
  DialogHeight := ScreenRect.B.Y - ScreenRect.A.Y - 4;
  if DialogWidth > 78 then DialogWidth := 78;
  if DialogWidth < 38 then DialogWidth := 38;
  if DialogHeight > 22 then DialogHeight := 22;
  if DialogHeight < 12 then DialogHeight := 12;

  R.Assign(2, 1, DialogWidth, DialogHeight);
  Dialog := New(PDialog, Init(R, 'Повний стан Laya / GET /health'));
  if Dialog = nil then Exit;

  Lines := New(PUnicodeStringCollection, Init(64, 16));
  if Lines = nil then
  begin
    Dispose(Dialog, Done);
    Exit;
  end;
  Count := 0;

  AddLine(Lines, Count, 'Поля GET /health');
  AddLine(Lines, Count, 'max_loaded: ' + JsonText(Health, 'max_loaded', 'NOT_VERIFIED'));
  AddLine(Lines, Count, 'device: ' + JsonText(Health, 'device', 'NOT_VERIFIED'));
  AddLine(Lines, Count, 'default_profile: ' +
    JsonText(Health, 'default_profile', 'NOT_VERIFIED'));
  AddLine(Lines, Count, 'auto_load_default: ' +
    JsonText(Health, 'auto_load_default', 'NOT_VERIFIED'));
  AddLine(Lines, Count, 'load_error: ' + JsonText(Health, 'load_error', 'NOT_VERIFIED'));
  AddArrayLines(Lines, Count, 'loaded', JsonField(Health, 'loaded'));
  AddArrayLines(Lines, Count, 'registered', JsonField(Health, 'registered'));
  AddArrayLines(Lines, Count, 'profiles', JsonField(Health, 'profiles'));
  AddLine(Lines, Count, 'auto_task_detection: ' +
    JsonText(Health, 'auto_task_detection', 'NOT_VERIFIED'));

  AddLine(Lines, Count, '');
  AddProfileDetails(Lines, Count, JsonField(Health, 'profile_details'),
    SelectedProfile);

  R.Assign(2, 2, DialogWidth - 2, DialogHeight - 3);
  Scroll := New(PScrollBar, Init(R));
  R.Assign(2, 2, DialogWidth - 3, DialogHeight - 3);
  ListBox := New(PListBox, Init(R, 1, Scroll));
  Dialog^.Insert(Scroll);
  Dialog^.Insert(ListBox);
  ListBox^.NewList(Lines);
  ListBox^.FocusItemNum(0);

  R.Assign((DialogWidth - 16) div 2, DialogHeight - 3,
    (DialogWidth - 16) div 2 + 16, DialogHeight - 1);
  Dialog^.Insert(New(PButton, Init(R, '~З~акрити', cmOK, bfDefault)));

  Desktop^.ExecView(Dialog);
  Dispose(Dialog, Done);
end;

end.
