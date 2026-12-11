unit schema_view;

{ Прокручуваний огляд канонічної /schema. Підписи й описи надходять із API. }

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Objects, UViews, UDialogs, fpjson, SysUtils;

var
  AsciiOnly: Boolean = False;

function SchemaLabelCount(Schema: TJSONData; const Question: string): Integer;
function BuildSchemaRows(Schema: TJSONData; const LastDomain, LastFailure: UnicodeString;
  MaxWidth: Integer): PUnicodeStringCollection;
function CreateSchemaDialog(Schema: TJSONData; const LastDomain, LastFailure: UnicodeString): PDialog;

implementation

function Field(Parent: TJSONData; const Name: string): TJSONData;
begin
  Result := nil;
  if (Parent <> nil) and (Parent.JSONType = jtObject) then
    Result := TJSONObject(Parent).Find(Name);
end;

function JsonText(Parent: TJSONData; const Name: string): UnicodeString;
var
  Value: TJSONData;
begin
  Value := Field(Parent, Name);
  if (Value = nil) or (Value.JSONType = jtNull) then
  begin
    if AsciiOnly then
      Exit('-');
    Exit('—');
  end;
  Result := UnicodeString(Value.AsString);
end;

function SchemaLabelCount(Schema: TJSONData; const Question: string): Integer;
var
  Questions, Node, Criteria: TJSONData;
begin
  Result := 0;
  Questions := Field(Schema, 'questions');
  Node := Field(Questions, Question);
  Criteria := Field(Node, 'criteria');
  if (Criteria <> nil) and (Criteria.JSONType = jtObject) then
    Result := TJSONObject(Criteria).Count;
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

function BuildSchemaRows(Schema: TJSONData; const LastDomain, LastFailure: UnicodeString;
  MaxWidth: Integer): PUnicodeStringCollection;
var
  Questions, Question, Criteria, Item: TJSONData;
  I, J, Count: Integer;
  QuestionName, LabelName, Description, Selected, Prefix: UnicodeString;
begin
  Result := New(PUnicodeStringCollection, Init(64, 16));
  if Result = nil then
    Exit;
  Count := 0;

  Questions := Field(Schema, 'questions');
  if (Questions = nil) or (Questions.JSONType <> jtObject) then
  begin
    AddWrapped(Result, Count, 'GET /schema: немає об’єкта questions.', MaxWidth);
    Exit;
  end;

  AddWrapped(Result, Count, 'Канонічна схема Laya — GET /schema', MaxWidth);
  AddWrapped(Result, Count, 'Джерело істини: scripts/schema.py; мітки не дублюються в Pascal.', MaxWidth);
  AddWrapped(Result, Count, 'Позначка [ВИБІР] — останній фактичний choice із /predict.', MaxWidth);
  AddWrapped(Result, Count, '', MaxWidth);

  for I := 0 to TJSONObject(Questions).Count - 1 do
  begin
    QuestionName := UnicodeString(TJSONObject(Questions).Names[I]);
    Question := TJSONObject(Questions).Items[I];
    AddWrapped(Result, Count, '=== ' + QuestionName + ' ===', MaxWidth);
    AddWrapped(Result, Count, 'type: ' + JsonText(Question, 'type'), MaxWidth);
    AddWrapped(Result, Count, 'instructions: ' + JsonText(Question, 'instructions'), MaxWidth);

    Selected := '';
    if QuestionName = 'domain' then
      Selected := LastDomain
    else if QuestionName = 'failure' then
      Selected := LastFailure;

    Criteria := Field(Question, 'criteria');
    if (Criteria <> nil) and (Criteria.JSONType = jtObject) then
    begin
      AddWrapped(Result, Count, 'criteria:', MaxWidth);
      for J := 0 to TJSONObject(Criteria).Count - 1 do
      begin
        LabelName := UnicodeString(TJSONObject(Criteria).Names[J]);
        Item := TJSONObject(Criteria).Items[J];
        Description := UnicodeString(Item.AsString);
        if (Selected <> '') and (Selected = LabelName) then
          Prefix := '> [ВИБІР] '
        else
          Prefix := '           ';
        AddWrapped(Result, Count, Prefix + LabelName + ': ' + Description, MaxWidth);
      end;
    end
    else
      AddWrapped(Result, Count, 'criteria: поле відсутнє.', MaxWidth);
    AddWrapped(Result, Count, '', MaxWidth);
  end;
end;

function CreateSchemaDialog(Schema: TJSONData; const LastDomain, LastFailure: UnicodeString): PDialog;
var
  R: Objects.TRect;
  Dialog: PDialog;
  Scroll: PScrollBar;
  ListBox: PListBox;
  Items: PUnicodeStringCollection;
begin
  Result := nil;
  R.Assign(2, 1, 78, 22);
  Dialog := New(PDialog, Init(R, 'Канонічна схема запитань Laya'));
  if Dialog = nil then
    Exit;

  R.Assign(73, 3, 74, 19);
  Scroll := New(PScrollBar, Init(R));
  R.Assign(2, 3, 73, 19);
  ListBox := New(PListBox, Init(R, 1, Scroll));
  Dialog^.Insert(Scroll);
  Dialog^.Insert(ListBox);

  Items := BuildSchemaRows(Schema, LastDomain, LastFailure, 68);
  if Items <> nil then
    ListBox^.NewList(Items);

  R.Assign(31, 19, 45, 21);
  Dialog^.Insert(New(PButton, Init(R, '~З~акрити', cmCancel, bfDefault)));
  Result := Dialog;
end;

end.
