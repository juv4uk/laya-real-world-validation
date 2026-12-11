unit schema_view;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  UViews, fpjson, SysUtils;

function BuildSchemaLines(SchemaData, LastAnswers: TJSONData): PUnicodeStringCollection;

implementation

function JsonField(Parent: TJSONData; const Name: string): TJSONData;
begin
  Result := nil;
  if (Parent <> nil) and (Parent.JSONType = jtObject) then
    Result := TJSONObject(Parent).Find(Name);
end;

function JsonText(Parent: TJSONData; const Name: string;
  const Missing: UnicodeString): UnicodeString;
var
  Value: TJSONData;
begin
  Value := JsonField(Parent, Name);
  if Value = nil then
    Exit(Missing);
  if Value.JSONType = jtNull then
    Exit('—');
  if Value.JSONType = jtString then
    Exit(UnicodeString(Value.AsString));
  Result := UnicodeString(Value.AsJSON);
end;

procedure AddLine(Items: PUnicodeStringCollection; var Count: Integer;
  const Value: UnicodeString);
begin
  Items^.AtInsert(Count, Value);
  Inc(Count);
end;

procedure AddWrapped(Items: PUnicodeStringCollection; var Count: Integer;
  const Value: UnicodeString; MaxWidth: Integer);
var
  Remaining, Part: UnicodeString;
  BreakAt: Integer;
begin
  Remaining := Value;
  if MaxWidth < 20 then
    MaxWidth := 20;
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

function BuildSchemaLines(SchemaData, LastAnswers: TJSONData): PUnicodeStringCollection;
var
  Items: PUnicodeStringCollection;
  Questions, Question, Criteria, Answer: TJSONData;
  I, J, Count: Integer;
  QuestionName, LabelName, SelectedChoice, Description: UnicodeString;
  Mark: UnicodeString;
begin
  Items := New(PUnicodeStringCollection, Init(64, 16));
  if Items = nil then
    Exit(nil);
  Count := 0;

  Questions := JsonField(SchemaData, 'questions');
  if (Questions = nil) or (Questions.JSONType <> jtObject) then
  begin
    AddLine(Items, Count, 'Канонічна схема: NOT_AVAILABLE');
    Result := Items;
    Exit;
  end;

  AddLine(Items, Count, 'КАНОНІЧНА СХЕМА ПИТАНЬ LAYA');
  AddWrapped(Items, Count,
    'Дані отримані безпосередньо з GET /schema; підписи та описи не дублюються в Pascal.',
    62);
  AddLine(Items, Count, '');

  for I := 0 to TJSONObject(Questions).Count - 1 do
  begin
    QuestionName := UnicodeString(TJSONObject(Questions).Names[I]);
    Question := TJSONObject(Questions).Items[I];

    AddLine(Items, Count, 'ПИТАННЯ: ' + QuestionName);
    AddLine(Items, Count, 'Тип: ' + JsonText(Question, 'type', 'NOT_AVAILABLE'));
    AddWrapped(Items, Count,
      'Інструкція: ' + JsonText(Question, 'instructions', 'NOT_AVAILABLE'), 62);

    Answer := JsonField(LastAnswers, UTF8Encode(QuestionName));
    SelectedChoice := JsonText(Answer, 'choice', '');
    Criteria := JsonField(Question, 'criteria');
    if (Criteria <> nil) and (Criteria.JSONType = jtObject) then
    begin
      AddLine(Items, Count, 'МІТКИ / КРИТЕРІЇ:');
      for J := 0 to TJSONObject(Criteria).Count - 1 do
      begin
        LabelName := UnicodeString(TJSONObject(Criteria).Names[J]);
        Description := JsonText(Criteria, UTF8Encode(LabelName), 'NOT_AVAILABLE');
        if (SelectedChoice <> '') and (LabelName = SelectedChoice) then
          Mark := '>> ОБРАНО МОДЕЛЛЮ: '
        else
          Mark := '   ';
        AddWrapped(Items, Count, Mark + LabelName + ': ' + Description, 62);
      end;
    end
    else
      AddLine(Items, Count, 'Мітки / критерії: NOT_AVAILABLE');

    AddLine(Items, Count, '');
  end;

  Result := Items;
end;

end.
