program TestStatusViews;

{$mode objfpc}{$H+}
{$codepage utf8}

uses
  Classes, SysUtils, fpjson, jsonparser, Status, Schema_View;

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
  StatusLines, SchemaLines: TStringList;
begin
  Health := GetJSON(
    '{"max_loaded":1,"device":"cuda","default_profile":"alpha",' +
    '"auto_load_default":true,"load_error":"synthetic-load-failure: missing tensor",' +
    '"loaded":["alpha"],"registered":["alpha","beta"],"profiles":["alpha"],' +
    '"auto_task_detection":false,"profile_details":{' +
    '"alpha":{"source":"artifacts/alpha","role":"scoped_research",' +
    '"description":"Alpha test profile","enabled":true}}}'
  );
  try
    StatusLines := BuildStatusLines(Health);
    try
      Require(Pos('synthetic-load-failure: missing tensor', StatusLines.Text) > 0,
        'the complete non-empty load_error must be visible');
      Require(Pos('device', StatusLines.Text) > 0, 'device field missing');
      Require(Pos('max_loaded', StatusLines.Text) > 0, 'max_loaded field missing');
      Require(Pos('default_profile', StatusLines.Text) > 0, 'default_profile field missing');
      Require(Pos('auto_load_default', StatusLines.Text) > 0, 'auto_load_default field missing');
      Require(Pos('registered', StatusLines.Text) > 0, 'registered field missing');
      Require(Pos('profiles', StatusLines.Text) > 0, 'profiles field missing');
      Require(Pos('auto_task_detection', StatusLines.Text) > 0, 'auto_task_detection field missing');
      Require(Pos('scoped_research', StatusLines.Text) > 0, 'profile role missing');
      Require(Pos('artifacts/alpha', StatusLines.Text) > 0, 'profile source missing');
    finally
      StatusLines.Free;
    end;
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
    SchemaLines := BuildSchemaLines(Schema, 'fixture_network', 'fixture_runtime');
    try
      Require(Pos('fixture_network', SchemaLines.Text) > 0, 'schema label missing');
      Require(Pos('Network description', SchemaLines.Text) > 0, 'schema description missing');
      if Pos(UTF8Encode('[ОБРАНО] fixture_network'), SchemaLines.Text) = 0 then
      begin
        WriteLn(StdErr, 'Schema fixture output:');
        WriteLn(StdErr, SchemaLines.Text);
        Require(False, 'domain choice is not highlighted');
      end;
      if Pos(UTF8Encode('[ОБРАНО] fixture_runtime'), SchemaLines.Text) = 0 then
      begin
        WriteLn(StdErr, 'Schema fixture output:');
        WriteLn(StdErr, SchemaLines.Text);
        Require(False, 'failure choice is not highlighted');
      end;
    finally
      SchemaLines.Free;
    end;
  finally
    Schema.Free;
  end;

  WriteLn('Status/schema view formatter tests: PASS');
end.
