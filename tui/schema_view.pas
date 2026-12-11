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
  SysUtils, fpjson;

{ Повний огляд схеми: кожне питання, його тип, інструкція та всі мітки.
  Selected — мітка, обрана в останньому прогнозі (порожній рядок = немає).
  Обрана мітка позначається маркером '>'. }
function SchemaPanel(Data: TJSONData; const Selected: UnicodeString): UnicodeString;

{ Скільки міток у питанні — для перевірок і для рядка стану. }
function SchemaLabelCount(Data: TJSONData; const Question: string): Integer;

{ Чи є питання у схемі. }
function SchemaHasQuestion(Data: TJSONData; const Question: string): Boolean;

implementation

const
  DASH = '—';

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

{ Мітка може бути або рядком, або об'єктом із полем name/id/label.
  Обидві форми трапляються в різних версіях схеми, тому читаємо терпимо,
  але нічого не вигадуємо: якщо не вдалося — повертаємо те, що є. }
function LabelName(Item: TJSONData): UnicodeString;
var
  Nested: TJSONData;
begin
  if Item = nil then
    Exit('');
  if Item.JSONType = jtString then
    Exit(UnicodeString(Item.AsString));
  if Item.JSONType = jtObject then
  begin
    Nested := FindData(Item, 'name');
    if Nested = nil then
      Nested := FindData(Item, 'id');
    if Nested = nil then
      Nested := FindData(Item, 'label');
    if Nested <> nil then
      Exit(UnicodeString(Nested.AsString));
  end;
  Result := '';
end;

{ Опис мітки — окреме поле об'єкта, якщо воно є. }
function LabelDescription(Item: TJSONData): UnicodeString;
begin
  Result := '';
  if (Item = nil) or (Item.JSONType <> jtObject) then
    Exit;
  Result := JsonText(Item, 'description', '');
  if Result = '' then
    Result := JsonText(Item, 'criteria', '');
end;

{ Мітки можуть лежати в полі labels, або в options, або в choices. }
function LabelsOf(Question: TJSONData): TJSONData;
begin
  Result := FindData(Question, 'labels');
  if Result = nil then
    Result := FindData(Question, 'options');
  if Result = nil then
    Result := FindData(Question, 'choices');
end;

function SchemaLabelCount(Data: TJSONData; const Question: string): Integer;
var
  Questions, Node, Labels: TJSONData;
begin
  Result := 0;
  Questions := FindData(Data, 'questions');
  Node := FindData(Questions, Question);
  Labels := LabelsOf(Node);
  if (Labels <> nil) and (Labels.JSONType = jtArray) then
    Result := TJSONArray(Labels).Count;
end;

function SchemaHasQuestion(Data: TJSONData; const Question: string): Boolean;
var
  Questions: TJSONData;
begin
  Questions := FindData(Data, 'questions');
  Result := FindData(Questions, Question) <> nil;
end;

function SchemaPanel(Data: TJSONData; const Selected: UnicodeString): UnicodeString;
var
  S: UnicodeString;
  Questions, Node, Labels, Item: TJSONData;
  Names: TStringList;
  I, J: Integer;
  Name, Marker: UnicodeString;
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
    TJSONObject(Questions).GetNames(Names);
    Names.Sort;
    for I := 0 to Names.Count - 1 do
    begin
      Name := UnicodeString(Names[I]);
      Node := TJSONObject(Questions).Find(Names[I]);

      S := S + #13#10 + '=== ' + Name + ' ===' + #13#10;
      S := S + '  тип: ' + JsonText(Node, 'type', DASH) + #13#10;

      Description := JsonText(Node, 'instructions', '');
      if Description <> '' then
        S := S + '  ' + Description + #13#10;

      Labels := LabelsOf(Node);
      if (Labels <> nil) and (Labels.JSONType = jtArray) then
      begin
        S := S + '  мітки (' + IntToStr(TJSONArray(Labels).Count) + '):' + #13#10;
        for J := 0 to TJSONArray(Labels).Count - 1 do
        begin
          Item := TJSONArray(Labels).Items[J];
          if LabelName(Item) = Selected then
            Marker := '> '
          else
            Marker := '  ';
          S := S + '    ' + Marker + LabelName(Item);
          Description := LabelDescription(Item);
          if Description <> '' then
            S := S + ' — ' + Description;
          S := S + #13#10;
        end;
      end
      else
        S := S + '  мітки: ' + DASH + #13#10;
    end;
  finally
    Names.Free;
  end;

  Result := S;
end;

end.
