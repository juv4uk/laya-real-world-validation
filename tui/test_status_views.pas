program TestStatusViews;

{$mode objfpc}{$H+}
{$codepage utf8}

uses
  Classes, SysUtils, fpjson, jsonparser, status, schema_view;

procedure Require(Condition: Boolean; const MessageText: string);
begin
  if not Condition then
  begin
    WriteLn(StdErr, 'FAIL: ', MessageText);
    Halt(1);
  end;
end;

var
  Health, Schema: TJSONData;
  HealthText, DiagnosticsText, SchemaText: UnicodeString;
begin
  Health := GetJSON(
    '{"max_loaded":1,"device":"cuda","default_profile":"alpha",' +
    '"auto_load_default":true,"load_error":"synthetic-load-failure: missing tensor",' +
    '"loaded":["alpha"],"registered":["alpha","beta"],"profiles":["alpha","beta"],' +
    '"auto_task_detection":false,"profile_details":{' +
    '"alpha":{"source":"artifacts/alpha","role":"scoped_research",' +
    '"description":"Alpha test profile","enabled":true},' +
    '"beta":{"source":"artifacts/beta","role":"replication_control",' +
    '"description":"Disabled test profile","enabled":false},' +
    '"gamma":{"source":"artifacts/gamma","role":"unknown_role",' +
    '"description":"Missing enabled fixture","enabled":null}},' +
    '"server_version":"LayaProfileServer/test","requests_total":3,' +
    '"requests_failed":1,"last_response_ms":12.5,"config_path":"profiles.yaml"}'
  );
  try
    HealthText := HealthPanel(Health);
    Require(HealthHasError(Health), 'non-empty load_error must be detected');
    Require(Pos('synthetic-load-failure: missing tensor', UTF8Encode(HealthText)) > 0,
      'full load_error must be visible in the health panel');
    Require(Pos('cuda', UTF8Encode(HealthText)) > 0, 'device field missing');
    Require(Pos('1 / 1', UTF8Encode(HealthText)) > 0, 'loaded/max_loaded fields missing');
    Require(Pos('artifacts/alpha', UTF8Encode(HealthText)) > 0, 'profile source missing');
    Require(Pos('scoped_research', UTF8Encode(HealthText)) > 0, 'profile role missing');
    Require(Pos('Alpha test profile', UTF8Encode(HealthText)) > 0, 'profile description missing');
    Require(Pos('Disabled test profile', UTF8Encode(HealthText)) > 0, 'disabled profile missing');
    Require(Pos('[не вказано]', UTF8Encode(HealthText)) > 0,
      'missing enabled metadata must not be displayed as true');

    DiagnosticsText := DiagnosticsPanel(Health);
    Require(Pos('LayaProfileServer/test', UTF8Encode(DiagnosticsText)) > 0,
      'backend version missing');
    Require(Pos('profiles.yaml', UTF8Encode(DiagnosticsText)) > 0,
      'configuration path missing');
  finally
    Health.Free;
  end;

  Schema := GetJSON(
    '{"questions":{' +
    '"domain":{"type":"choice","instructions":"Choose a subsystem",' +
    '"criteria":{"fixture_network":"Network description",' +
    '"fixture_ui":"UI description"}},' +
    '"failure":{"type":"choice","instructions":"Choose a failure",' +
    '"criteria":{"fixture_runtime":"Runtime description",' +
    '"fixture_unknown":"Unknown description"}}}}'
  );
  try
    SchemaText := SchemaPanel(Schema, 'fixture_network', 'fixture_runtime');
    Require(Pos('fixture_network', UTF8Encode(SchemaText)) > 0, 'domain label missing');
    Require(Pos('Network description', UTF8Encode(SchemaText)) > 0, 'domain description missing');
    Require(Pos('> fixture_network', UTF8Encode(SchemaText)) > 0,
      'domain prediction choice is not highlighted');
    Require(Pos('> fixture_runtime', UTF8Encode(SchemaText)) > 0,
      'failure prediction choice is not highlighted');
    Require(SchemaLabelCount(Schema, 'domain') = 2, 'domain criteria were not enumerated');
    Require(SchemaLabelCount(Schema, 'failure') = 2, 'failure criteria were not enumerated');
  finally
    Schema.Free;
  end;

  WriteLn('Status/schema view formatter tests: PASS');
end.
