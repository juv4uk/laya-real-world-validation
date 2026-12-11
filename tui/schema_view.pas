unit Schema_View;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Classes, SysUtils, fpjson;

function BuildSchemaLines(SchemaResponse: TJSONData;
  const DomainChoice, FailureChoice: UnicodeString): TStringList;

implementation

procedure AddLine(Lines: TStringList; const Value: UnicodeString);
begin
  Lines.Add(UTF8Encode(Value));
end;

function FindField(Parent: TJSONData; const Key: string): TJSONData;
begin
  Result := nil;
  if (Parent <> nil) and (Parent.JSONType = jtObject) then
    Result := TJSONObject(Parent).Find(Key);
end;

function JsonText(Value: TJSONData; const Missing: UnicodeString): UnicodeString;
begin
  if Value = nil then
    Exit(Missing);
  if Value.JSONType = jtNull then
    Exit('—');
  if Value.JSONType = jtString then
    Exit(UnicodeString(Value.AsString));
  Result := UnicodeString(Value.AsJSON);
end;

function ChoiceForTask(const TaskName: string;
  const DomainChoice, FailureChoice: UnicodeString): UnicodeString;
begin
  if TaskName = 'domain' then
    Exit(DomainChoice);
  if TaskName = 'failure' then
    Exit(FailureChoice);
  Result := '';
end;

procedure AddTask(Lines: TStringList; const TaskName: string;
  Question: TJSONData; const Selected: UnicodeString);
var
  TypeValue, Instructions, Criteria, Description: TJSONData;
  I: Integer;
  LabelName: string;
begin
  AddLine(Lines, '');
  AddLine(Lines, 'ЗАДАЧА: ' + UnicodeString(TaskName));
  TypeValue := FindField(Question, 'type');
  Instructions := FindField(Question, 'instructions');
  AddLine(Lines, 'Тип: ' + JsonText(TypeValue, 'NOT_VERIFIED'));
  AddLine(Lines, 'Інструкція: ' + JsonText(Instructions, 'NOT_VERIFIED'));

  Criteria := FindField(Question, 'criteria');
  AddLine(Lines, 'Мітки та описи:');
  if Criteria = nil then
  begin
    AddLine(Lines, '  criteria: NOT_VERIFIED');
    Exit;
  end;
  if Criteria.JSONType <> jtObject then
  begin
    AddLine(Lines, '  criteria має неочікуваний формат: ' +
      UnicodeString(Criteria.AsJSON));
    Exit;
  end;

  for I := 0 to TJSONObject(Criteria).Count - 1 do
  begin
    LabelName := TJSONObject(Criteria).Names[I];
    Description := TJSONObject(Criteria).Items[I];
    if (Selected <> '') and (UnicodeString(LabelName) = Selected) then
      AddLine(Lines, '  > [ОБРАНО] ' + UnicodeString(LabelName) +
        ' — ' + JsonText(Description, 'NOT_VERIFIED'))
    else
      AddLine(Lines, '    ' + UnicodeString(LabelName) +
        ' — ' + JsonText(Description, 'NOT_VERIFIED'));
  end;
end;

function BuildSchemaLines(SchemaResponse: TJSONData;
  const DomainChoice, FailureChoice: UnicodeString): TStringList;
var
  Questions, Question: TJSONData;
  I: Integer;
  TaskName: string;
begin
  Result := TStringList.Create;
  if (SchemaResponse = nil) or (SchemaResponse.JSONType <> jtObject) then
  begin
    AddLine(Result, 'GET /schema: NOT_VERIFIED — немає коректної JSON-відповіді.');
    Exit;
  end;

  Questions := FindField(SchemaResponse, 'questions');
  if (Questions = nil) or (Questions.JSONType <> jtObject) then
  begin
    AddLine(Result, 'Поле questions відсутнє або має неочікуваний формат.');
    Exit;
  end;

  AddLine(Result, 'КАНОНІЧНА СХЕМА LAYA (джерело: GET /schema → scripts/schema.py)');
  for I := 0 to TJSONObject(Questions).Count - 1 do
  begin
    TaskName := TJSONObject(Questions).Names[I];
    Question := TJSONObject(Questions).Items[I];
    AddTask(Result, TaskName, Question,
      ChoiceForTask(TaskName, DomainChoice, FailureChoice));
  end;

  AddLine(Result, '');
  if DomainChoice = '' then
    AddLine(Result, 'Останній вибір domain: NOT_VERIFIED')
  else
    AddLine(Result, 'Останній вибір domain: ' + DomainChoice);
  if FailureChoice = '' then
    AddLine(Result, 'Останній вибір failure: NOT_VERIFIED')
  else
    AddLine(Result, 'Останній вибір failure: ' + FailureChoice);
end;

end.
