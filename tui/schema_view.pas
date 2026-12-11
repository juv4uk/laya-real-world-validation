unit schema_view;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Objects, UViews, UDialogs, UApp, Classes, SysUtils, fpjson;

procedure ShowSchemaView(SchemaData, PredictionData: TJSONData);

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
  Result := UnicodeString(Value.AsString);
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
    while (BreakAt > 1) and (Remaining[BreakAt] <> ' ') do Dec(BreakAt);
    if BreakAt <= 1 then BreakAt := MaxWidth;
    Line := Trim(Copy(Remaining, 1, BreakAt));
    AddLine(List, Count, Line);
    Delete(Remaining, 1, BreakAt);
    Remaining := TrimLeft(Remaining);
  end;
  AddLine(List, Count, Remaining);
end;

function LastChoice(Prediction, Answers: TJSONData;
  const QuestionName: string): UnicodeString;
var
  Answer: TJSONData;
begin
  Answer := FindField(Answers, QuestionName);
  Result := FieldText(Answer, 'choice', '');
end;

procedure ShowSchemaView(SchemaData, PredictionData: TJSONData);
var
  Questions, Answers, Question, Criteria, Value: TJSONData;
  R: Objects.TRect;
  Dialog: PDialog;
  Scroll: PScrollBar;
  ListBox: PListBox;
  List: PUnicodeStringCollection;
  I, J, Count: Integer;
  QuestionName, LabelName, Description, Choice: UnicodeString;
begin
  Questions := FindField(SchemaData, 'questions');
  Answers := FindField(PredictionData, 'answers');

  R.Assign(2, 1, 78, 23);
  Dialog := New(PDialog, Init(R, 'Канонічна схема запитань Laya'));
  if Dialog = nil then Exit;

  R.Assign(2, 2, 73, 3);
  Dialog^.Insert(New(PStaticText, Init(R,
    'Джерело: GET /schema → scripts/schema.py. Позначено останній прогноз.')));

  R.Assign(74, 3, 75, 19);
  Scroll := New(PScrollBar, Init(R));
  R.Assign(2, 3, 74, 19);
  ListBox := New(PListBox, Init(R, 1, Scroll));
  Dialog^.Insert(Scroll);
  Dialog^.Insert(ListBox);

  List := New(PUnicodeStringCollection, Init(48, 16));
  if List <> nil then
  begin
    Count := 0;
    if (Questions = nil) or (Questions.JSONType <> jtObject) then
      AppendWrapped(List, Count,
        'NOT_VERIFIED: backend не надав об''єкт questions у /schema.', 66)
    else
      for I := 0 to TJSONObject(Questions).Count - 1 do
      begin
        QuestionName := UnicodeString(TJSONObject(Questions).Names[I]);
        Question := TJSONObject(Questions).Items[I];
        AppendWrapped(List, Count, '=== ' + UpperCase(QuestionName) + ' ===', 66);
        AppendWrapped(List, Count, 'Тип: ' +
          FieldText(Question, 'type', 'NOT_VERIFIED'), 66);
        AppendWrapped(List, Count, 'Інструкція: ' +
          FieldText(Question, 'instructions', 'NOT_VERIFIED'), 66);

        Criteria := FindField(Question, 'criteria');
        Choice := LastChoice(PredictionData, Answers, UTF8Encode(QuestionName));
        if (Criteria <> nil) and (Criteria.JSONType = jtObject) then
          for J := 0 to TJSONObject(Criteria).Count - 1 do
          begin
            LabelName := UnicodeString(TJSONObject(Criteria).Names[J]);
            Value := TJSONObject(Criteria).Items[J];
            Description := UnicodeString(Value.AsString);
            if (Choice <> '') and (Choice = LabelName) then
            begin
              AppendWrapped(List, Count,
                '>>> ОБРАНО МОДЕЛЛЮ: ' + LabelName + ' <<<', 66);
              AppendWrapped(List, Count, LabelName + ': ' + Description, 66);
            end
            else
              AppendWrapped(List, Count, LabelName + ': ' + Description, 66);
          end
        else
          AppendWrapped(List, Count,
            'NOT_VERIFIED: schema не містить об''єкта criteria.', 66);
        AddLine(List, Count, '');
      end;
    ListBox^.NewList(List);
  end;

  R.Assign(29, 20, 47, 22);
  Dialog^.Insert(New(PButton, Init(R, '~З~акрити', cmOK, bfDefault)));
  Desktop^.ExecView(Dialog);
  Dispose(Dialog, Done);
end;

end.
