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
  Health, Schema: TJSONData;
  HealthText, SchemaText: UnicodeString;
begin
  status.AsciiOnly := True;
  schema_view.AsciiOnly := True;
  Health := GetJSON(
    '{"device":"cuda","max_loaded":1,"default_profile":"tech",'
    + '"auto_load_default":true,"load_error":"RuntimeError: synthetic-load-failure",'
    + '"loaded":["tech"],"registered":["base","tech","disabled"],'
    + '"profiles":["base","tech"],"auto_task_detection":false,'
    + '"profile_details":{"tech":{"source":"artifacts/tech","role":"scoped_research",'
    + '"description":"Technical profile","enabled":true},'
    + '"disabled":{"source":"artifacts/disabled","role":"control",'
    + '"description":"Disabled profile","enabled":false},'
    + '"partial":{"source":"bare-checkpoint"}},'
    + '"server_version":"test/1","requests_total":7,"requests_failed":1,'
    + '"last_response_ms":12.5,"config_path":"profiles.yaml"}'
  );
  try
    HealthText := HealthPanel(Health) + DiagnosticsPanel(Health);
    RequireContains('load_error marker','!!! ПОМИЛКА АВТОЗАВАНТАЖЕННЯ:',HealthText);
    RequireContains('synthetic load_error','RuntimeError: synthetic-load-failure',HealthText);
    RequireContains('profile source','source: artifacts/tech',HealthText);
    RequireContains('disabled profile','[enabled: ні]',HealthText);
    RequireContains('registered list','base, tech, disabled',HealthText);
    RequireContains('missing metadata key','enabled: NOT_VERIFIED',HealthText);
    RequireContains('diagnostics requests','7 (збоїв: 1)',HealthText);
    RequireContains('last response duration','12.5 мс',HealthText);
  finally
    Health.Free;
  end;

  Schema := GetJSON(
    '{"questions":{"domain":{"type":"choice","instructions":"Domain instructions",'
    + '"criteria":{"domain_label":"Domain description"}},'
    + '"failure":{"type":"choice","instructions":"Failure instructions",'
    + '"criteria":{"failure_label":"Failure description"}}}}'
  );
  try
    SchemaText := SchemaPanel(Schema, 'domain_label', 'failure_label');
    RequireContains('domain selected choice','> domain_label',SchemaText);
    RequireContains('failure selected choice','> failure_label',SchemaText);
    RequireContains('domain description','Domain description',SchemaText);
    RequireContains('failure description','Failure description',SchemaText);
  finally
    Schema.Free;
  end;
  WriteLn('Status/schema view formatter tests: PASS');
end.
