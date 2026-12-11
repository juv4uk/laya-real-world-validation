program TestTuiViews;

{$mode objfpc}{$H+}
{$codepage utf8}

uses
  SysUtils, fpjson, jsonparser, status, schema_view;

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
  HealthText, SchemaText: UnicodeString;
begin
  Health := GetJSON(
    '{"max_loaded":1,"device":"cuda","default_profile":"alpha",' +
    '"auto_load_default":true,"load_error":"synthetic-load-failure: missing tensor",' +
    '"loaded":["alpha"],"registered":["alpha","beta"],"profiles":["alpha"],' +
    '"auto_task_detection":false,"server_version":"test/1",' +
    '"requests_total":7,"requests_failed":2,"last_response_ms":19,' +
    '"config_path":"profiles.yaml","profile_details":{' +
    '"alpha":{"source":"artifacts/alpha","role":"scoped_research",' +
    '"description":"Alpha profile","enabled":true},' +
    '"disabled":{"source":"artifacts/disabled","role":"control",' +
    '"description":"Disabled profile","enabled":false},' +
    '"incomplete":{"source":"artifacts/incomplete","role":null,' +
    '"description":null,"enabled":null}}}'
  );
  try
    HealthText := HealthPanel(Health);
    Require(HealthHasError(Health), 'non-empty load_error must be detected');
    Require(Pos('!!! Помилка', HealthText) = 1,
      'load_error must be the first visible health row');
    Require(Pos('synthetic-load-failure: missing tensor', HealthText) > 0,
      'the complete load_error must be visible');
    Require(Pos('Пристрій', HealthText) > 0, 'device must be visible');
    Require(Pos('У пам', HealthText) > 0, 'loaded/max_loaded must be visible');
    Require(Pos('Типовий', HealthText) > 0, 'default_profile must be visible');
    Require(Pos('Автозавантаж.', HealthText) > 0, 'auto_load_default must be visible');
    Require(Pos('Зареєстровано', HealthText) > 0, 'registered must be visible');
    Require(Pos('Автовизнач. задачі', HealthText) > 0,
      'auto_task_detection must be visible');
    Require(Pos('source: artifacts/alpha', HealthText) > 0,
      'profile source must be shown');
    Require(Pos('роль: scoped_research', HealthText) > 0,
      'profile role must be shown');
    Require(Pos('Alpha profile', HealthText) > 0,
      'profile description must be shown');
    Require(Pos('[enabled: ні]', HealthText) > 0,
      'disabled profiles must remain visible');
    Require(Pos('enabled: NOT_VERIFIED', HealthText) > 0,
      'missing enabled metadata must not be invented');
    Require(Pos('requests_total', HealthText) = 0,
      'diagnostic fields are formatted in DiagnosticsPanel, not duplicated here');
  finally
    Health.Free;
  end;

  Health := GetJSON('{"load_error":null}');
  try
    Require(not HealthHasError(Health), 'null load_error is not an error');
  finally
    Health.Free;
  end;

  Schema := GetJSON(
    '{"questions":{' +
    '"domain":{"type":"choice","instructions":"Choose a subsystem",' +
    '"criteria":{"fixture_domain_selected":"Domain selected description",' +
    '"fixture_domain_other":"Other domain description"}},' +
    '"failure":{"type":"choice","instructions":"Choose a failure",' +
    '"criteria":{"fixture_failure_selected":"Failure selected description",' +
    '"fixture_failure_other":"Other failure description"}}}}'
  );
  try
    SchemaText := SchemaPanel(Schema, 'fixture_domain_selected',
      'fixture_failure_selected');
    Require(Pos('type: choice', SchemaText) > 0,
      'schema question type must be visible');
    Require(Pos('Choose a subsystem', SchemaText) > 0,
      'domain instructions must be visible');
    Require(Pos('Choose a failure', SchemaText) > 0,
      'failure instructions must be visible');
    Require(Pos('Domain selected description', SchemaText) > 0,
      'domain description must be visible');
    Require(Pos('Failure selected description', SchemaText) > 0,
      'failure description must be visible');
    Require(Pos('> fixture_domain_selected', SchemaText) > 0,
      'domain choice must be highlighted independently');
    Require(Pos('> fixture_failure_selected', SchemaText) > 0,
      'failure choice must be highlighted independently');
  finally
    Schema.Free;
  end;

  WriteLn('TUI status/schema fixtures: PASS');
end.
