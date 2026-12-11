program TestStatusViews;

{$mode objfpc}{$H+}
{$codepage utf8}

uses
  SysUtils, fpjson, jsonparser, status, schema_view;

procedure RequireContains(const Context, Needle, Haystack: UnicodeString);
begin
  if Pos(Needle, Haystack) = 0 then
    raise Exception.Create(UTF8Encode(Context + ': missing "' + Needle + '"'));
end;

var
  Health, Schema, Questions, DomainNode, FailureNode, Criteria: TJSONObject;
  HealthText, SchemaText: UnicodeString;
  I: Integer;
begin
  status.AsciiOnly := True;
  schema_view.AsciiOnly := True;

  Health := TJSONObject(GetJSON(
    '{"device":"cuda","max_loaded":1,"default_profile":"tech",'
    + '"auto_load_default":true,"load_error":"RuntimeError: synthetic-load-failure",'
    + '"loaded":["tech"],"registered":["base","tech","disabled"],'
    + '"profiles":["base","tech"],"auto_task_detection":false,'
    + '"profile_details":{"tech":{"source":"artifacts/tech","role":"scoped_research",'
    + '"description":"Technical profile","enabled":true},'
    + '"disabled":{"source":"artifacts/disabled","role":"control",'
    + '"description":"Disabled profile","enabled":false},'
    + '"partial":{"source":"artifacts/partial","role":"partial",'
    + '"description":"Enabled value deliberately omitted"}},'
    + '"server_version":"test/1","requests_total":7,"requests_failed":1,'
    + '"last_response_ms":12.5,"config_path":"profiles.yaml"}'
  ));
  try
    HealthText := HealthPanel(Health) + DiagnosticsPanel(Health);
    RequireContains('load_error first and marked','!!! Помилка',HealthText);
    RequireContains('synthetic load_error','RuntimeError: synthetic-load-failure',HealthText);
    RequireContains('device','Пристрій',HealthText);
    RequireContains('memory count and loaded name','1 / 1: tech',HealthText);
    RequireContains('default profile','Типовий',HealthText);
    RequireContains('auto load','Автозавантаж.',HealthText);
    RequireContains('registered profiles','base, tech, disabled',HealthText);
    RequireContains('registered count fields','Зареєстровано',HealthText);
    RequireContains('profiles','Профілі',HealthText);
    RequireContains('auto task detection','Автовизнач. задачі',HealthText);
    RequireContains('profile source','source: artifacts/tech',HealthText);
    RequireContains('disabled profile','[вимкнено]',HealthText);
    RequireContains('omitted enabled metadata','[NOT_VERIFIED]',HealthText);
    RequireContains('diagnostics requests','7 (збоїв: 1)',HealthText);
    RequireContains('fractional response time','12.5 мс',HealthText);
    RequireContains('config path','profiles.yaml',HealthText);
    if Pos('—', HealthText) > 0 then
      raise Exception.Create('ASCII fallback must not contain an em dash');
  finally
    Health.Free;
  end;

  Schema := TJSONObject.Create;
  Questions := TJSONObject.Create;
  DomainNode := TJSONObject.Create;
  FailureNode := TJSONObject.Create;
  Criteria := TJSONObject.Create;
  DomainNode.Add('type', 'choice');
  DomainNode.Add('instructions', 'Domain instructions');
  for I := 1 to 6 do
    Criteria.Add('d' + IntToStr(I), 'Domain description ' + IntToStr(I));
  DomainNode.Add('criteria', Criteria);
  Questions.Add('domain', DomainNode);

  FailureNode.Add('type', 'choice');
  FailureNode.Add('instructions', 'Failure instructions');
  Criteria := TJSONObject.Create;
  for I := 1 to 8 do
    Criteria.Add('f' + IntToStr(I), 'Failure description ' + IntToStr(I));
  FailureNode.Add('criteria', Criteria);
  Questions.Add('failure', FailureNode);
  Schema.Add('questions', Questions);

  try
    if SchemaLabelCount(Schema, 'domain') <> 6 then
      raise Exception.Create('domain schema must contain six criteria');
    if SchemaLabelCount(Schema, 'failure') <> 8 then
      raise Exception.Create('failure schema must contain eight criteria');
    SchemaText := SchemaPanel(Schema, 'd1', 'f1');
    RequireContains('domain selected choice','> d1',SchemaText);
    RequireContains('failure selected choice','> f1',SchemaText);
    RequireContains('domain instructions','Domain instructions',SchemaText);
    RequireContains('failure instructions','Failure instructions',SchemaText);
    RequireContains('domain description','Domain description 1',SchemaText);
    RequireContains('failure description','Failure description 1',SchemaText);
    RequireContains('all last labels are in the schema','d6',SchemaText);
    RequireContains('all failure labels are in the schema','f8',SchemaText);
  finally
    Schema.Free;
  end;

  WriteLn('Status/schema view formatter tests: PASS');
end.
