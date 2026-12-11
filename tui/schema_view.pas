// Vyshnia Terminal — огляд схеми запитань.
//
// Джерело істини — scripts/schema.py через GET /schema. Цей модуль НЕ
// містить жодного задубльованого підпису мітки: усі назви, типи й описи
// приходять із JSON.
//
// Реальна форма /schema (перевірено на scripts/schema.py):
//
//   {"questions": {
//      "domain":  {"type": "choice", "instructions": "...",
//                  "criteria": {"build_toolchain": "Компілятор, ...", ...}},
//      "failure": {"type": "choice", "instructions": "...",
//                  "criteria": {...}}}}
//
// Тобто мітки — це КЛЮЧІ обʼєкта criteria, а описи — його значення.
unit Schema_View;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Classes, fpjson;

// Розгортає /schema у плоский список рядків для прокручуваного вікна.
// SelectedQuestion/SelectedLabel (якщо не порожні) позначаються маркером,
// щоб було видно, що саме модель обрала в останньому прогнозі.
function BuildSchemaLines(Questions: TJSONObject;
  const SelectedQuestion, SelectedLabel: string): TStringList;

// Кількість міток у запитанні — для перевірки «6 domain, 8 failure».
function CountLabels(Questions: TJSONObject; const Question: string): Integer;

implementation

uses
  SysUtils;

function FieldText(Item: TJSONObject; const Name: string): string;
var
  Data: TJSONData;
begin
  Result := '';
  if Item = nil then
    Exit;
  Data := Item.Find(Name);
  if (Data <> nil) and (Data.JSONType = jtString) then
    Result := Trim(Data.AsString);
end;

function CriteriaOf(Item: TJSONObject): TJSONObject;
var
  Data: TJSONData;
begin
  Result := nil;
  if Item = nil then
    Exit;
  Data := Item.Find('criteria');
  if (Data <> nil) and (Data.JSONType = jtObject) then
    Result := TJSONObject(Data);
end;

function CountLabels(Questions: TJSONObject; const Question: string): Integer;
var
  Node: TJSONData;
  Criteria: TJSONObject;
begin
  Result := 0;
  if Questions = nil then
    Exit;
  Node := Questions.Find(Question);
  if (Node = nil) or (Node.JSONType <> jtObject) then
    Exit;
  Criteria := CriteriaOf(TJSONObject(Node));
  if Criteria <> nil then
    Result := Criteria.Count;
end;

function BuildSchemaLines(Questions: TJSONObject;
  const SelectedQuestion, SelectedLabel: string): TStringList;
var
  QIndex, LIndex: Integer;
  Question, Criteria: TJSONObject;
  QuestionData: TJSONData;
  Marker, LabelName: string;
begin
  Result := TStringList.Create;
  if Questions = nil then
  begin
    Result.Add('Схема недоступна: /schema не відповів.');
    Exit;
  end;

  for QIndex := 0 to Questions.Count - 1 do
  begin
    QuestionData := Questions.Items[QIndex];
    if (QuestionData = nil) or (QuestionData.JSONType <> jtObject) then
      Continue;
    Question := TJSONObject(QuestionData);
    Criteria := CriteriaOf(Question);

    Result.Add('');
    Result.Add(Format('%s — %s, міток: %d',
      [Questions.Names[QIndex], FieldText(Question, 'type'),
       CountLabels(Questions, Questions.Names[QIndex])]));
    Result.Add(StringOfChar('-', 60));
    if FieldText(Question, 'instructions') <> '' then
      Result.Add('  ' + FieldText(Question, 'instructions'));

    if Criteria = nil then
      Continue;
    for LIndex := 0 to Criteria.Count - 1 do
    begin
      LabelName := Criteria.Names[LIndex];
      Marker := '  ';
      if SameText(Questions.Names[QIndex], SelectedQuestion) and
         SameText(LabelName, SelectedLabel) then
        Marker := '> ';
      Result.Add(Format('%s%s', [Marker, LabelName]));
      if Criteria.Items[LIndex].JSONType = jtString then
        Result.Add('      ' + Trim(Criteria.Items[LIndex].AsString));
    end;
  end;
end;

end.
