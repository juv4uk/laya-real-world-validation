unit schema_view;

{ Огляд схеми запитань Vyshnia Terminal.

  Джерело істини — scripts/schema.py через GET /schema. У цьому модулі
  НЕМАЄ жодного задубльованого підпису мітки: усе, що показується,
  приходить із відповіді бекенда.

  Модуль навмисно не залежить від Free Vision: лише рядки. }

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Classes, SysUtils, fpjson;

var
  { Коли True, панель не використовує жодного не-ASCII гліфа.
    Перемикається з laya-tui.pas тим самим прапорцем --ascii. }
  AsciiOnly: Boolean = False;

{ Повний огляд схеми: кожне питання, його тип, інструкція та всі мітки.
  Selected — мітка, обрана в останньому прогнозі (порожній рядок = немає).
  Обрана мітка позначається маркером '>'. }
function SchemaPanel(Data: TJSONData; const SelectedDomain, SelectedFailure: UnicodeString): UnicodeString;

{ Скільки міток у питанні — для перевірок і для рядка стану. }
function SchemaLabelCount(Data: TJSONData; const Question: string): Integer;

{ Чи є питання у схемі. }
function SchemaHasQuestion(Data: TJSONData; const Question: string): Boolean;

implementation

function DashText: UnicodeString;
begin
  if AsciiOnly then
    Result := '-'
  else
    Result := '—';
end;

function FindData(Parent: TJSONData; const Key: string): TJSONData;
begin
  Result := nil;
  if Parent = nil then
    Exit;
  if Parent.JSONType = jtObject then
    Result := TJSONObject(Parent).Find(Key);
end;

function JsonText(Parent: TJSONData; const Key: string;
  const DefaultValue: UnicodeString): UnicodeString;
var
  Value: TJSONData;
begin
  Value := FindData(Parent, Key);
  if (Value = nil) or (Value.JSONType = jtNull) then
    Exit(DefaultValue);
  Result := UnicodeString(Value.AsString);
end;

{ Мітки — це КЛЮЧІ об'єкта criteria, а значення — опис мітки.
  Перевірено за scripts/schema.py: DOMAIN_QUESTION і FAILURE_QUESTION
  мають саме {"type", "instructions", "criteria"}, де criteria —
  об'єкт «мітка → опис». Жодного масиву labels/options/choices немає. }
function LabelsOf(Question: TJSONData): TJSONData;
begin
  Result := FindData(Question, 'criteria');
end;

function SchemaLabelCount(Data: TJSONData; const Question: string): Integer;
var
  Questions, Node, Labels: TJSONData;
begin
  Result := 0;
  Questions := FindData(Data, 'questions');
  Node := FindData(Questions, Question);
  Labels := LabelsOf(Node);
  if (Labels <> nil) and (Labels.JSONType = jtObject) then
    Result := TJSONObject(Labels).Count;
end;

function SchemaHasQuestion(Data: TJSONData; const Question: string): Boolean;
var
  Questions: TJSONData;
begin
  Questions := FindData(Data, 'questions');
  Result := FindData(Questions, Question) <> nil;
end;

function SchemaPanel(Data: TJSONData; const SelectedDomain, SelectedFailure: UnicodeString): UnicodeString;
var
  S: UnicodeString;
  Questions, Node, Labels, Item: TJSONData;
  Names, LabelNames: TStringList;
  I, J: Integer;
  Name, Marker, SelectedForQuestion: UnicodeString;
  Description: UnicodeString;
begin
  if Data = nil then
    Exit('Схема ще не завантажена.' + #13#10);

  Questions := FindData(Data, 'questions');
  if (Questions = nil) or (Questions.JSONType <> jtObject) then
    Exit('Схема порожня.' + #13#10);

  S := 'Схема запитань (джерело: scripts/schema.py через /schema)' + #13#10;

  Names := TStringList.Create;
  try
    for I := 0 to TJSONObject(Questions).Count - 1 do
      Names.Add(TJSONObject(Questions).Names[I]);
    Names.Sort;
    for I := 0 to Names.Count - 1 do
    begin
      Name := UnicodeString(Names[I]);
      Node := TJSONObject(Questions).Find(Names[I]);
      SelectedForQuestion := '';
      if Name = 'domain' then
        SelectedForQuestion := SelectedDomain
      else if Name = 'failure' then
        SelectedForQuestion := SelectedFailure;

      S := S + #13#10 + '=== ' + Name + ' ===' + #13#10;
      S := S + '  тип: ' + JsonText(Node, 'type', DashText) + #13#10;

      Description := JsonText(Node, 'instructions', '');
      if Description <> '' then
        S := S + '  ' + Description + #13#10;

      Labels := LabelsOf(Node);
      if (Labels <> nil) and (Labels.JSONType = jtObject) then
      begin
        LabelNames := TStringList.Create;
        try
          for J := 0 to TJSONObject(Labels).Count - 1 do
            LabelNames.Add(TJSONObject(Labels).Names[J]);
          LabelNames.Sort;
          S := S + '  мітки (' + IntToStr(LabelNames.Count) + '):' + #13#10;
          for J := 0 to LabelNames.Count - 1 do
          begin
            if UnicodeString(LabelNames[J]) = SelectedForQuestion then
              Marker := '> '
            else
              Marker := '  ';
            S := S + '    ' + Marker + UnicodeString(LabelNames[J]) + #13#10;
            Item := TJSONObject(Labels).Find(LabelNames[J]);
            if (Item <> nil) and (Item.JSONType <> jtNull) then
              S := S + '        ' + UnicodeString(Item.AsString) + #13#10;
          end;
        finally
          LabelNames.Free;
        end;
      end
      else
        S := S + '  мітки: ' + DashText + #13#10;
    end;
  finally
    Names.Free;
  end;

  Result := S;
end;

end.
