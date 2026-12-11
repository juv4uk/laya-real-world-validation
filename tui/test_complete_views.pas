program TestCompleteViews;

{$mode objfpc}{$H+}
{$codepage utf8}

uses
  SysUtils, fpjson, status, schema_view;

procedure Require(Condition: Boolean; const MessageText: string);
begin
  if not Condition then
  begin
    WriteLn('FAIL: ', MessageText);
    Halt(1);
  end;
end;

var
  HealthData, SchemaData, PredictionData: TJSONData;
  HealthPanel, HealthDetails, SchemaText: UnicodeString;
begin
  HealthData := GetJSON(
    '{"device":"cpu","max_loaded":1,"default_profile":"alpha",' +
    '"auto_load_default":true,' +
    '"load_error":"SyntheticLoadFailure: checkpoint missing",' +
    '"loaded":[],"registered":["alpha"],"profiles":["alpha"],' +
    '"auto_task_detection":false,' +
    '"profile_details":{"alpha":{"source":"artifacts/alpha",' +
    '"role":"scoped_research","description":"Synthetic alpha profile",' +
    '"enabled":true}}}'
  );
  SchemaData := GetJSON(
    '{"questions":{' +
    '"domain":{"type":"choice","instructions":"Choose a subsystem",' +
    '"criteria":{"fixture_network":"Network description",' +
    '"fixture_ui":"UI description"}},' +
    '"failure":{"type":"choice","instructions":"Choose a failure",' +
    '"criteria":{"fixture_runtime":"Runtime description",' +
    '"fixture_unknown":"Unknown description"}}}}'
  );
  PredictionData := GetJSON(
    '{"answers":{' +
    '"domain":{"choice":"fixture_network"},' +
    '"failure":{"choice":"fixture_runtime"}}}'
  );
  try
    HealthPanel := FormatHealthPanel(HealthData);
    HealthDetails := FormatHealthDetails(HealthData);
    SchemaText := FormatSchemaView(SchemaData, PredictionData);

    Require(
      Pos('!!! load_error: SyntheticLoadFailure', HealthPanel) > 0,
      'the permanent health panel must expose the synthetic load_error'
    );
    Require(
      Pos('SyntheticLoadFailure: checkpoint missing', HealthDetails) > 0,
      'the full load_error cause must be available in the health details'
    );
    Require(
      (Pos('source: artifacts/alpha', HealthDetails) > 0) and
      (Pos('role: scoped_research', HealthDetails) > 0) and
      (Pos('description: Synthetic alpha profile', HealthDetails) > 0) and
      (Pos('enabled: так', HealthDetails) > 0),
      'profile_details fields must appear in health details'
    );
    Require(
      (Pos('>> [ОБРАНО] fixture_network: Network description', SchemaText) > 0) and
      (Pos('>> [ОБРАНО] fixture_runtime: Runtime description', SchemaText) > 0),
      'both actual /predict choices must be highlighted in the schema view'
    );

    WriteLn('Status/schema formatter fixtures: PASS');
  finally
    HealthData.Free;
    SchemaData.Free;
    PredictionData.Free;
  end;
end.
