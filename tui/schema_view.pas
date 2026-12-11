unit schema_view;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Classes, SysUtils, fpjson;

function FormatSchemaView(Schema, Prediction: TJSONData): UnicodeString;

implementation

function FindField(Parent: TJSONData; const Key: string): TJSONData;
begin
  Result := nil;
  if (Parent <> nil) and (Parent.JSONType = jtObject) then
    Result := TJSONObject(Parent).Find(Key);
end;

function DataText(Value: TJSONData; const DefaultValue: UnicodeString): UnicodeString;
begin
  if (Value = nil) or (Value.JSONType = jtNull) then
    Exit(DefaultValue);
  if Value.JSONType in [jtString, jtNumber, jtBoolean] then
    Exit(UnicodeString(Value.AsString));
  Result := UnicodeString(Value.AsJSON);
end;

function QuestionAnswer(Answers: TJSONData; const QuestionName: string): UnicodeString;
var
  Answer: TJSONData;
begin
  Answer := FindField(Answers, QuestionName);
  Result := DataText(FindField(Answer, 'choice'), '');
end;

function FormatSchemaView(Schema, Prediction: TJSONData): UnicodeString;
var
  Questions, Question, Criteria, Answers, Entry: TJSONData;
  I, J, TotalLabels: Integer;
  QuestionName, LabelName, Description, Selected: UnicodeString;
begin
  Result := '';
  Questions := FindField(Schema, 'questions');
  if (Questions = nil) or (Questions.JSONType <> jtObject) then
    Exit('Backend не повернув об''єкт questions у GET /schema.');

  Answers := FindField(Prediction, 'answers');
  TotalLabels := 0;
  Result := 'КАНОНІЧНА СХЕМА GET /schema' + #13#10 +
    'Джерело: scripts/schema.py → ProfileService.schema()' + #13#10 +
    'Підписи й описи нижче читаються з відповіді API.' + #13#10#13#10;

  for I := 0 to TJSONObject(Questions).Count - 1 do
  begin
    QuestionName := UnicodeString(TJSONObject(Questions).Names[I]);
    Question := TJSONObject(Questions).Items[I];
    Selected := QuestionAnswer(Answers, UTF8Encode(QuestionName));

    Result := Result + 'ЗАПИТАННЯ: ' + QuestionName + #13#10 +
      'Тип: ' + DataText(FindField(Question, 'type'), '—') + #13#10 +
      'Інструкція: ' + DataText(FindField(Question, 'instructions'), '—') + #13#10;

    if FindField(Question, 'description') <> nil then
      Result := Result + 'Опис: ' +
        DataText(FindField(Question, 'description'), '—') + #13#10;

    Criteria := FindField(Question, 'criteria');
    if (Criteria <> nil) and (Criteria.JSONType = jtObject) then
    begin
      Result := Result + 'МІТКИ (' +
        IntToStr(TJSONObject(Criteria).Count) + '):' + #13#10;
      Inc(TotalLabels, TJSONObject(Criteria).Count);
      for J := 0 to TJSONObject(Criteria).Count - 1 do
      begin
        LabelName := UnicodeString(TJSONObject(Criteria).Names[J]);
        Entry := TJSONObject(Criteria).Items[J];
        Description := DataText(Entry, '—');
        if LabelName = Selected then
          Result := Result + '>> [ОБРАНО] ' + LabelName + ': ' + Description + #13#10
        else
          Result := Result + '   ' + LabelName + ': ' + Description + #13#10;
      end;
    end
    else
      Result := Result + 'Мітки: у schema немає об''єкта criteria.' + #13#10;

    if Selected <> '' then
      Result := Result + 'Вибір останнього прогнозу: ' + Selected + #13#10
    else
      Result := Result + 'Вибір останнього прогнозу: ще немає.' + #13#10;

    Result := Result + #13#10;
  end;

  Result := Result + 'Усього міток у відповіді API: ' + IntToStr(TotalLabels);
end;

end.
