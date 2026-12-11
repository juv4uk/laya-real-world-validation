unit LayaSchemaView;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Classes, SysUtils, fpjson;

procedure AppendSchemaLines(Lines: TStrings; Schema,
  LastPrediction: TJSONData; MaxWidth: Integer);

implementation

function FindData(Parent: TJSONData; const Key: string): TJSONData;
begin
  Result := nil;
  if (Parent <> nil) and (Parent.JSONType = jtObject) then
    Result := TJSONObject(Parent).Find(Key);
end;

function TextField(Parent: TJSONData; const Key: string): UnicodeString;
var
  Value: TJSONData;
begin
  Value := FindData(Parent, Key);
  if (Value = nil) or (Value.JSONType = jtNull) then
    Result := ''
  else
    Result := UnicodeString(Value.AsString);
end;

procedure AddWrapped(Lines: TStrings; const Prefix, Value: UnicodeString;
  MaxWidth: Integer);
var
  Remaining, Part, Continuation: UnicodeString;
  Width, BreakAt: Integer;
begin
  Width := MaxWidth;
  if Width < 24 then
    Width := 24;
  Remaining := Value;
  Continuation := StringOfChar(' ', Length(Prefix));

  if Remaining = '' then
  begin
    Lines.Add(UTF8Encode(Prefix));
    Exit;
  end;

  while Length(Prefix) + Length(Remaining) > Width do
  begin
    BreakAt := Width - Length(Prefix);
    if Length(Prefix) = Length(Continuation) then
      BreakAt := Width - Length(Continuation);
    while (BreakAt > 1) and (Remaining[BreakAt] <> ' ') do
      Dec(BreakAt);
    if BreakAt <= 1 then
      BreakAt := Width - Length(Prefix);
    if BreakAt < 1 then
      BreakAt := 1;

    Part := Copy(Remaining, 1, BreakAt);
    while (Length(Part) > 0) and (Part[Length(Part)] = ' ') do
      Delete(Part, Length(Part), 1);
    Lines.Add(UTF8Encode(Prefix + Part));
    Delete(Remaining, 1, BreakAt);
    while (Length(Remaining) > 0) and (Remaining[1] = ' ') do
      Delete(Remaining, 1, 1);
    Prefix := Continuation;
  end;
  Lines.Add(UTF8Encode(Prefix + Remaining));
end;

function LastChoice(LastPrediction: TJSONData;
  const TaskKey: UnicodeString): UnicodeString;
var
  Answers, TaskAnswer: TJSONData;
begin
  Result := '';
  Answers := FindData(LastPrediction, 'answers');
  TaskAnswer := FindData(Answers, UTF8Encode(TaskKey));
  Result := TextField(TaskAnswer, 'choice');
end;

procedure AppendSchemaLines(Lines: TStrings; Schema,
  LastPrediction: TJSONData; MaxWidth: Integer);
var
  Questions, Question, Criteria: TJSONData;
  I: Integer;
  TaskKey, Chosen, LabelName, Description, TypeName, Instructions,
    Prefix: UnicodeString;
begin
  Lines.Add('КАНОНІЧНА СХЕМА LAYA  |  GET /schema');
  Questions := FindData(Schema, 'questions');
  if (Questions = nil) or (Questions.JSONType <> jtObject) then
  begin
    Lines.Add('NOT_AVAILABLE: questions відсутні або мають неправильний формат.');
    Exit;
  end;

  for I := 0 to TJSONObject(Questions).Count - 1 do
  begin
    TaskKey := UnicodeString(TJSONObject(Questions).Names[I]);
    Question := TJSONObject(Questions).Items[I];
    Chosen := LastChoice(LastPrediction, TaskKey);

    Lines.Add('');
    Lines.Add('ЗАПИТАННЯ: ' + UTF8Encode(TaskKey));
    TypeName := TextField(Question, 'type');
    AddWrapped(Lines, 'Тип: ', TypeName, MaxWidth);
    Instructions := TextField(Question, 'instructions');
    AddWrapped(Lines, 'Інструкція: ', Instructions, MaxWidth);

    if Chosen <> '' then
      AddWrapped(Lines, 'Останній вибір: ', Chosen, MaxWidth)
    else
      Lines.Add('Останній вибір: ще немає прогнозу для цього запитання.');

    Criteria := FindData(Question, 'criteria');
    Lines.Add('МІТКИ ТА ОПИСИ');
    if (Criteria = nil) or (Criteria.JSONType <> jtObject) then
    begin
      Lines.Add('criteria: NOT_AVAILABLE');
      Continue;
    end;

    for I := 0 to TJSONObject(Criteria).Count - 1 do
    begin
      LabelName := UnicodeString(TJSONObject(Criteria).Names[I]);
      Description := UnicodeString(TJSONObject(Criteria).Items[I].AsString);
      if (Chosen <> '') and (Chosen = LabelName) then
        Prefix := '>>> [ОБРАНО] ' + LabelName + ': '
      else
        Prefix := '    ' + LabelName + ': ';
      AddWrapped(Lines, Prefix, Description, MaxWidth);
    end;
  end;
end;

end.
