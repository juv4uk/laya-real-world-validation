unit LayaSchemaView;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  fpjson;

procedure ShowSchemaView(Schema: TJSONData; Answers: TJSONData);
procedure ShowRawJsonView(const RawJson: UTF8String;
  const Profile: UnicodeString; const ElapsedMs, ResponseBytes: Int64);

implementation

uses
  Objects, UApp, UViews, UDialogs, UMenus, Classes, SysUtils;

function JsonField(Parent: TJSONData; const Key: string): TJSONData;
begin
  Result := nil;
  if (Parent <> nil) and (Parent.JSONType = jtObject) then
    Result := TJSONObject(Parent).Find(Key);
end;

function JsonText(Parent: TJSONData; const Key: string;
  const DefaultValue: UnicodeString): UnicodeString;
var
  Value: TJSONData;
begin
  Value := JsonField(Parent, Key);
  if Value = nil then Exit(DefaultValue);
  if Value.JSONType = jtNull then Exit(DefaultValue);
  if Value.JSONType = jtString then
    Exit(UnicodeString(Value.AsString));
  Result := UnicodeString(Value.AsJSON);
end;

procedure AddLine(List: PUnicodeStringCollection; var Count: Integer;
  const Value: UnicodeString);
begin
  List^.AtInsert(Count, Value);
  Inc(Count);
end;

procedure AddWrapped(List: PUnicodeStringCollection; var Count: Integer;
  const Prefix, Value: UnicodeString; MaxWidth: Integer);
var
  Remaining, Line: UnicodeString;
  BreakAt, Available: Integer;
begin
  Remaining := Value;
  Available := MaxWidth - Length(Prefix);
  if Available < 12 then Available := 12;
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
    Line := Copy(Remaining, 1, BreakAt);
    while (Length(Line) > 0) and (Line[Length(Line)] = ' ') do
      Delete(Line, Length(Line), 1);
    AddLine(List, Count, Prefix + Line);
    Delete(Remaining, 1, BreakAt);
    while (Length(Remaining) > 0) and (Remaining[1] = ' ') do
      Delete(Remaining, 1, 1);
  end;
  AddLine(List, Count, Prefix + Remaining);
end;

function SelectedChoice(Answers: TJSONData; const QuestionName: UnicodeString): UnicodeString;
var
  Answer: TJSONData;
begin
  Answer := JsonField(Answers, UTF8Encode(QuestionName));
  Result := JsonText(Answer, 'choice', '');
end;

procedure AddQuestion(List: PUnicodeStringCollection; var Count: Integer;
  const Name: UnicodeString; Question, Answers: TJSONData; MaxWidth: Integer);
var
  Criteria, Item: TJSONData;
  I: Integer;
  LabelName, Description, Choice, Prefix: UnicodeString;
begin
  AddLine(List, Count, '');
  AddLine(List, Count, 'ЗАПИТАННЯ: ' + Name);
  AddLine(List, Count, 'Тип: ' + JsonText(Question, 'type', 'NOT_VERIFIED'));
  AddWrapped(List, Count, 'Інструкція: ',
    JsonText(Question, 'instructions', 'NOT_VERIFIED'), MaxWidth);

  Criteria := JsonField(Question, 'criteria');
  if (Criteria = nil) or (Criteria.JSONType <> jtObject) then
  begin
    AddLine(List, Count, 'Мітки: NOT_VERIFIED (у /schema немає criteria)');
    Exit;
  end;

  AddLine(List, Count, 'Мітки / описи (вибір останнього прогнозу позначено [X]):');
  Choice := SelectedChoice(Answers, Name);
  for I := 0 to TJSONObject(Criteria).Count - 1 do
  begin
    LabelName := UnicodeString(TJSONObject(Criteria).Names[I]);
    Item := TJSONObject(Criteria).Items[I];
    if Item.JSONType = jtString then
      Description := UnicodeString(Item.AsString)
    else
      Description := UnicodeString(Item.AsJSON);
    if (Choice <> '') and (Choice = LabelName) then
      Prefix := '[X] '
    else
      Prefix := '[ ] ';
    AddWrapped(List, Count, Prefix + LabelName + ': ', Description, MaxWidth);
  end;
end;

procedure ShowSchemaView(Schema: TJSONData; Answers: TJSONData);
var
  Questions, Question: TJSONData;
  I, Count, DialogWidth, DialogHeight, MaxWidth: Integer;
  Name: UnicodeString;
  ScreenRect, R: Objects.TRect;
  Dialog: PDialog;
  Scroll: PScrollBar;
  ListBox: PListBox;
  Lines: PUnicodeStringCollection;
begin
  Questions := JsonField(Schema, 'questions');
  if (Questions = nil) or (Questions.JSONType <> jtObject) then
    Exit;

  Desktop^.GetExtent(ScreenRect);
  DialogWidth := ScreenRect.B.X - ScreenRect.A.X - 4;
  DialogHeight := ScreenRect.B.Y - ScreenRect.A.Y - 4;
  if DialogWidth > 78 then DialogWidth := 78;
  if DialogWidth < 38 then DialogWidth := 38;
  if DialogHeight > 22 then DialogHeight := 22;
  if DialogHeight < 12 then DialogHeight := 12;
  MaxWidth := DialogWidth - 8;

  R.Assign(2, 1, DialogWidth, DialogHeight);
  Dialog := New(PDialog, Init(R, 'Канонічна схема Laya / GET /schema'));
  if Dialog = nil then Exit;

  Lines := New(PUnicodeStringCollection, Init(48, 16));
  if Lines = nil then
  begin
    Dispose(Dialog, Done);
    Exit;
  end;
  Count := 0;
  AddLine(Lines, Count, 'Джерело: scripts/schema.py через GET /schema.');
  AddLine(Lines, Count, 'Всі назви та описи нижче отримані з відповіді backend.');
  for I := 0 to TJSONObject(Questions).Count - 1 do
  begin
    Name := UnicodeString(TJSONObject(Questions).Names[I]);
    Question := TJSONObject(Questions).Items[I];
    AddQuestion(Lines, Count, Name, Question, Answers, MaxWidth);
  end;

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

procedure AddRawWrapped(List: PUnicodeStringCollection; var Count: Integer;
  const Value: UnicodeString; MaxWidth: Integer);
var
  Remaining: UnicodeString;
begin
  Remaining := Value;
  if Remaining = '' then
  begin
    AddLine(List, Count, '');
    Exit;
  end;
  while Length(Remaining) > MaxWidth do
  begin
    AddLine(List, Count, Copy(Remaining, 1, MaxWidth));
    Delete(Remaining, 1, MaxWidth);
  end;
  AddLine(List, Count, Remaining);
end;

procedure ShowRawJsonView(const RawJson: UTF8String;
  const Profile: UnicodeString; const ElapsedMs, ResponseBytes: Int64);
var
  ScreenRect, R: Objects.TRect;
  Dialog: PDialog;
  Scroll: PScrollBar;
  ListBox: PListBox;
  Lines: PUnicodeStringCollection;
  Count, DialogWidth, DialogHeight, MaxWidth, StartAt, I: Integer;
  RawText, LineText: UnicodeString;
begin
  if RawJson = '' then Exit;
  Desktop^.GetExtent(ScreenRect);
  DialogWidth := ScreenRect.B.X - ScreenRect.A.X - 4;
  DialogHeight := ScreenRect.B.Y - ScreenRect.A.Y - 4;
  if DialogWidth > 78 then DialogWidth := 78;
  if DialogWidth < 38 then DialogWidth := 38;
  if DialogHeight > 22 then DialogHeight := 22;
  if DialogHeight < 12 then DialogHeight := 12;
  MaxWidth := DialogWidth - 8;

  R.Assign(2, 1, DialogWidth, DialogHeight);
  Dialog := New(PDialog, Init(R, 'Сирий JSON останнього прогнозу'));
  if Dialog = nil then Exit;

  Lines := New(PUnicodeStringCollection, Init(32, 16));
  if Lines = nil then
  begin
    Dispose(Dialog, Done);
    Exit;
  end;
  Count := 0;
  AddLine(Lines, Count, 'Профіль: ' + Profile);
  AddLine(Lines, Count, 'Тривалість HTTP POST /predict: ' +
    UnicodeString(IntToStr(ElapsedMs)) + ' ms');
  AddLine(Lines, Count, 'Розмір тіла відповіді: ' +
    UnicodeString(IntToStr(ResponseBytes)) + ' bytes');
  AddLine(Lines, Count, 'Нижче — тіло HTTP-відповіді без переформатування:');

  // UTF8String carries its encoding; assignment converts to UnicodeString.
  RawText := UnicodeString(RawJson);
  StartAt := 1;
  I := 1;
  while I <= Length(RawText) do
  begin
    if (RawText[I] = #10) or (RawText[I] = #13) then
    begin
      LineText := Copy(RawText, StartAt, I - StartAt);
      AddRawWrapped(Lines, Count, LineText, MaxWidth);
      if (RawText[I] = #13) and (I < Length(RawText)) and
        (RawText[I + 1] = #10) then
        Inc(I);
      StartAt := I + 1;
    end;
    Inc(I);
  end;
  LineText := Copy(RawText, StartAt, Length(RawText) - StartAt + 1);
  AddRawWrapped(Lines, Count, LineText, MaxWidth);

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
