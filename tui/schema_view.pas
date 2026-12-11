// Vyshnia Terminal — огляд схеми запитань.
//
// Джерело істини — scripts/schema.py через GET /schema. Цей модуль НЕ
// містить жодного задубльованого підпису мітки: усі назви, типи й описи
// приходять із JSON. Якщо бекенд додасть мітку, вона зʼявиться тут сама.
unit SchemaView;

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
  if Data <> nil then
    Result := Trim(Data.AsString);
end;

function CountLabels(Questions: TJSONObject; const Question: string): Integer;
var
  Node: TJSONData;
begin
  Result := 0;
  if Questions = nil then
    Exit;
  Node := Questions.Find(Question);
  if (Node <> nil) and (Node.JSONType = jtObject) then
    Result := TJSONObject(Node).Count;
end;

function BuildSchemaLines(Questions: TJSONObject;
  const SelectedQuestion, SelectedLabel: string): TStringList;
var
  QIndex, LIndex: Integer;
  Question, LabelNode: TJSONObject;
  LabelData: TJSONData;
  Marker: string;
begin
  Result := TStringList.Create;
  if Questions = nil then
  begin
    Result.Add('Схема недоступна: /schema не відповів.');
    Exit;
  end;

  for QIndex := 0 to Questions.Count - 1 do
  begin
    Question := TJSONObject(Questions.Items[QIndex]);
    if Question = nil then
      Continue;
    Result.Add('');
    Result.Add(Format('%s — міток: %d', [Questions.Names[QIndex], Question.Count]));
    Result.Add(StringOfChar('─', 60));

    for LIndex := 0 to Question.Count - 1 do
    begin
      LabelData := Question.Items[LIndex];
      if (LabelData = nil) or (LabelData.JSONType <> jtObject) then
        Continue;
      LabelNode := TJSONObject(LabelData);

      Marker := '  ';
      if SameText(Questions.Names[QIndex], SelectedQuestion) and
         SameText(Question.Names[LIndex], SelectedLabel) then
        Marker := '> ';

      Result.Add(Format('%s%s  [%s]', [Marker, Question.Names[LIndex],
        FieldText(LabelNode, 'type')]));
      if FieldText(LabelNode, 'description') <> '' then
        Result.Add('      ' + FieldText(LabelNode, 'description'));
      if FieldText(LabelNode, 'instructions') <> '' then
        Result.Add('      інструкція: ' + FieldText(LabelNode, 'instructions'));
      if FieldText(LabelNode, 'criteria') <> '' then
        Result.Add('      критерії: ' + FieldText(LabelNode, 'criteria'));
    end;
  end;
end;

end.
