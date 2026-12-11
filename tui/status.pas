unit status;

{ Повна read-only панель GET /health і серверної діагностики. }

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Classes, SysUtils, fpjson;

var
  AsciiOnly: Boolean = False;

function FactLine(const Caption, ValueText: UnicodeString): UnicodeString;
function HealthPanel(Data: TJSONData): UnicodeString;
function HealthHasError(Data: TJSONData): Boolean;
function HealthErrorText(Data: TJSONData): UnicodeString;
function DiagnosticsPanel(Data: TJSONData): UnicodeString;

implementation

const
  CAPTION_WIDTH = 18;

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
  if (Parent <> nil) and (Parent.JSONType = jtObject) then
    Result := TJSONObject(Parent).Find(Key);
end;

function JsonValueText(Value: TJSONData;
  const DefaultValue: UnicodeString): UnicodeString;
var
  I: Integer;
begin
  if Value = nil then
    Exit(DefaultValue);
  if Value.JSONType = jtNull then
    Exit(DashText);

  case Value.JSONType of
    jtArray:
      begin
        Result := '';
        for I := 0 to TJSONArray(Value).Count - 1 do
        begin
          if Result <> '' then
            Result := Result + ', ';
          Result := Result + UnicodeString(TJSONArray(Value).Items[I].AsString);
        end;
        if Result = '' then
          Result := DashText;
      end;
    jtObject:
      Result := UnicodeString(Value.AsJSON);
    jtBoolean:
      if Value.AsBoolean then
        Result := 'так'
      else
        Result := 'ні';
  else
    Result := UnicodeString(Value.AsString);
    if Result = '' then
      Result := DefaultValue;
  end;
end;

function JsonFieldText(Parent: TJSONData; const Key: string;
  const DefaultValue: UnicodeString): UnicodeString;
begin
  Result := JsonValueText(FindData(Parent, Key), DefaultValue);
end;

function JsonIntegerText(Parent: TJSONData; const Key: string): UnicodeString;
var
  Value: TJSONData;
begin
  Value := FindData(Parent, Key);
  if Value = nil then
    Exit('NOT_VERIFIED');
  if Value.JSONType = jtNull then
    Exit(DashText);
  Result := IntToStr(Value.AsInteger);
end;

function JsonArrayCountText(Parent: TJSONData; const Key: string): UnicodeString;
var
  Value: TJSONData;
begin
  Value := FindData(Parent, Key);
  if Value = nil then
    Exit('NOT_VERIFIED');
  if Value.JSONType <> jtArray then
    Exit('NOT_VERIFIED');
  Result := IntToStr(TJSONArray(Value).Count);
end;

function PadRight(const Text: UnicodeString; Width_: Integer): UnicodeString;
begin
  Result := Text;
  while Length(Result) < Width_ do
    Result := Result + ' ';
end;

function FactLine(const Caption, ValueText: UnicodeString): UnicodeString;
begin
  Result := PadRight(Caption + ':', CAPTION_WIDTH) + ' ' + ValueText + #13#10;
end;

function HealthErrorText(Data: TJSONData): UnicodeString;
var
  Value: TJSONData;
begin
  Value := FindData(Data, 'load_error');
  if Value = nil then
    Exit('NOT_VERIFIED');
  if Value.JSONType = jtNull then
    Exit('');
  Result := UnicodeString(Value.AsString);
end;

function HealthHasError(Data: TJSONData): Boolean;
var
  Value: UnicodeString;
begin
  Value := HealthErrorText(Data);
  Result := (Value <> '') and (Value <> 'NOT_VERIFIED');
end;

function HealthPanel(Data: TJSONData): UnicodeString;
var
  S, ErrorText, EnabledText: UnicodeString;
  Details, Entry: TJSONData;
  Names: TStringList;
  I: Integer;
begin
  if Data = nil then
    Exit('GET /health: NOT_VERIFIED' + #13#10);

  ErrorText := HealthErrorText(Data);
  if HealthHasError(Data) then
    S := '!!! ПОМИЛКА АВТОЗАВАНТАЖЕННЯ: ' + ErrorText + #13#10
  else if ErrorText = 'NOT_VERIFIED' then
    S := FactLine('load_error', 'NOT_VERIFIED')
  else
    S := FactLine('Помилка', DashText);

  S := S + FactLine('Пристрій', JsonFieldText(Data, 'device', 'NOT_VERIFIED'));
  S := S + FactLine('У пам''яті',
    JsonArrayCountText(Data, 'loaded') + ' / ' + JsonIntegerText(Data, 'max_loaded'));
  S := S + FactLine('Завантажені', JsonFieldText(Data, 'loaded', 'NOT_VERIFIED'));
  S := S + FactLine('Типовий', JsonFieldText(Data, 'default_profile', 'NOT_VERIFIED'));
  S := S + FactLine('Автозавантаж.',
    JsonFieldText(Data, 'auto_load_default', 'NOT_VERIFIED'));
  S := S + FactLine('Зареєстровано', JsonArrayCountText(Data, 'registered'));
  S := S + FactLine('Список реєстру', JsonFieldText(Data, 'registered', 'NOT_VERIFIED'));
  S := S + FactLine('Профілі', JsonFieldText(Data, 'profiles', 'NOT_VERIFIED'));
  S := S + FactLine('Автовизнач. задачі',
    JsonFieldText(Data, 'auto_task_detection', 'NOT_VERIFIED'));

  Details := FindData(Data, 'profile_details');
  if Details = nil then
    S := S + #13#10 + 'profile_details: NOT_VERIFIED' + #13#10
  else if Details.JSONType = jtObject then
  begin
    Names := TStringList.Create;
    try
      for I := 0 to TJSONObject(Details).Count - 1 do
        Names.Add(TJSONObject(Details).Names[I]);
      Names.Sort;
      S := S + #13#10 + 'Метадані всіх профілів:' + #13#10;
      for I := 0 to Names.Count - 1 do
      begin
        Entry := TJSONObject(Details).Find(Names[I]);
        EnabledText := JsonFieldText(Entry, 'enabled', 'NOT_VERIFIED');
        S := S + '  ' + UnicodeString(Names[I]) +
          ' [enabled: ' + EnabledText + ']' + #13#10;
        S := S + FactLine('    source', JsonFieldText(Entry, 'source', 'NOT_VERIFIED'));
        S := S + FactLine('    role', JsonFieldText(Entry, 'role', 'NOT_VERIFIED'));
        S := S + FactLine('    description',
          JsonFieldText(Entry, 'description', 'NOT_VERIFIED'));
      end;
    finally
      Names.Free;
    end;
  end
  else
    S := S + #13#10 + 'profile_details: NOT_VERIFIED' + #13#10;

  Result := S;
end;

function DiagnosticsPanel(Data: TJSONData): UnicodeString;
var
  S, LastText: UnicodeString;
  Last: TJSONData;
begin
  if Data = nil then
    Exit('Діагностика: NOT_VERIFIED' + #13#10);

  Last := FindData(Data, 'last_response_ms');
  if Last = nil then
    LastText := 'NOT_VERIFIED'
  else if Last.JSONType = jtNull then
    LastText := DashText
  else
    LastText := FloatToStrF(Last.AsFloat, ffFixed, 10, 1) + ' мс';

  S := 'Діагностика сервера' + #13#10;
  S := S + FactLine('Версія', JsonFieldText(Data, 'server_version', 'NOT_VERIFIED'));
  S := S + FactLine('Запитів',
    JsonIntegerText(Data, 'requests_total') + ' (збоїв: ' +
    JsonIntegerText(Data, 'requests_failed') + ')');
  S := S + FactLine('Останній predict', LastText);
  S := S + FactLine('Конфігурація',
    JsonFieldText(Data, 'config_path', 'NOT_VERIFIED'));
  Result := S;
end;

end.
