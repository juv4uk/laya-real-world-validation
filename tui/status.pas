unit status;

{ Панель стану Vyshnia Terminal.

  Показує ВСІ поля GET /health, а не підмножину. Нічого не обчислює:
  бере готові значення з відповіді бекенда.

  Цей модуль навмисно НЕ залежить від Free Vision: лише рядки.
  Так його можна перевірити окремо від віконного шару. }

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Classes, SysUtils, fpjson;

var
  { Коли True, панель не використовує жодного не-ASCII гліфа.
    Перемикається з laya-tui.pas тим самим прапорцем --ascii. }
  AsciiOnly: Boolean = False;

{ Один рядок «підпис: значення» з вирівняним підписом. }
function FactLine(const Caption, ValueText: UnicodeString): UnicodeString;

{ Тіло панелі стану: усі поля /health.
  Data може бути nil — тоді панель чесно каже, що даних немає. }
function HealthPanel(Data: TJSONData): UnicodeString;

{ Чи є в /health непорожній load_error. Використовується, щоб підсвітити
  панель інверсією, а не ховати помилку в лог. }
function HealthHasError(Data: TJSONData): Boolean;

{ Текст помилки завантаження, або порожній рядок. }
function HealthErrorText(Data: TJSONData): UnicodeString;

{ Діагностика сервера: версія, лічильники запитів, останній час,
  шлях до конфігурації. Це стан сервера, не моделі. }
function DiagnosticsPanel(Data: TJSONData): UnicodeString;

implementation

const
  CAPTION_WIDTH = 16;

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

function JsonInt(Parent: TJSONData; const Key: string;
  DefaultValue: Integer): Integer;
var
  Value: TJSONData;
begin
  Value := FindData(Parent, Key);
  if (Value = nil) or (Value.JSONType = jtNull) then
    Exit(DefaultValue);
  Result := Value.AsInteger;
end;

function JsonValueText(Value: TJSONData;
  const DefaultValue: UnicodeString): UnicodeString;
var
  I: Integer;
  Part: UnicodeString;
begin
  if (Value = nil) or (Value.JSONType = jtNull) then
    Exit(DefaultValue);

  case Value.JSONType of
    jtArray:
      begin
        Result := '';
        for I := 0 to TJSONArray(Value).Count - 1 do
        begin
          Part := UnicodeString(TJSONArray(Value).Items[I].AsString);
          if Result <> '' then
            Result := Result + ', ';
          Result := Result + Part;
        end;
        if Result = '' then
          Result := DefaultValue;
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

function JsonBool(const Parent: TJSONData; const Key: string;
  DefaultValue: Boolean): Boolean;
var
  Value: TJSONData;
begin
  Value := FindData(Parent, Key);
  if (Value = nil) or (Value.JSONType = jtNull) then
    Exit(DefaultValue);
  Result := Value.AsBoolean;
end;

function JsonArrayCount(Parent: TJSONData; const Key: string): Integer;
var
  Value: TJSONData;
begin
  Result := 0;
  Value := FindData(Parent, Key);
  if (Value = nil) or (Value.JSONType <> jtArray) then
    Exit;
  Result := TJSONArray(Value).Count;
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

function YesNo(Value: Boolean): UnicodeString;
begin
  if Value then
    Result := 'так'
  else
    Result := 'ні';
end;

function HealthErrorText(Data: TJSONData): UnicodeString;
begin
  Result := JsonText(Data, 'load_error', '');
end;

function HealthHasError(Data: TJSONData): Boolean;
begin
  Result := HealthErrorText(Data) <> '';
end;

function HealthPanel(Data: TJSONData): UnicodeString;
var
  S: UnicodeString;
  Loaded, MaxLoaded: Integer;
  Details: TJSONData;
  Names: TStringList;
  I: Integer;
  Entry, EnabledValue: TJSONData;
  ErrorText: UnicodeString;
begin
  if Data = nil then
    Exit('Backend ще не перевірено.' + #13#10);

  MaxLoaded := JsonInt(Data, 'max_loaded', 1);
  Loaded := JsonArrayCount(Data, 'loaded');

  S := FactLine('Пристрій', JsonText(Data, 'device', DashText));
  S := S + FactLine('У пам''яті',
    IntToStr(Loaded) + ' / ' + IntToStr(MaxLoaded) + ': ' +
    JsonFieldText(Data, 'loaded', DashText));
  S := S + FactLine('Типовий',
    JsonText(Data, 'default_profile', DashText));
  S := S + FactLine('Автозавантаж.',
    YesNo(JsonBool(Data, 'auto_load_default', False)));
  S := S + FactLine('Зареєстровано',
    JsonFieldText(Data, 'registered', DashText));
  S := S + FactLine('Профілі',
    JsonFieldText(Data, 'profiles', DashText));
  S := S + FactLine('Автовизнач. задачі',
    YesNo(JsonBool(Data, 'auto_task_detection', False)));

  ErrorText := HealthErrorText(Data);
  if ErrorText = '' then
    S := S + FactLine('Помилка', DashText)
  else
    S := S + FactLine('Помилка', ErrorText);

  { Метадані профілів із profiles.yaml через /health. }
  Details := FindData(Data, 'profile_details');
  if (Details <> nil) and (Details.JSONType = jtObject) then
  begin
    Names := TStringList.Create;
    try
      for I := 0 to TJSONObject(Details).Count - 1 do
        Names.Add(TJSONObject(Details).Names[I]);
      Names.Sort;
      if Names.Count > 0 then
      begin
        S := S + #13#10 + 'Профілі:' + #13#10;
        for I := 0 to Names.Count - 1 do
        begin
          Entry := TJSONObject(Details).Find(Names[I]);
          S := S + '  ' + UnicodeString(Names[I]);
          EnabledValue := FindData(Entry, 'enabled');
          if (EnabledValue = nil) or (EnabledValue.JSONType <> jtBoolean) then
            S := S + ' [NOT_VERIFIED]'
          else if EnabledValue.AsBoolean then
            S := S + ' [увімкнено]'
          else
            S := S + ' [вимкнено]';
          S := S + #13#10;
          S := S + '      source: ' + JsonText(Entry, 'source', DashText) + #13#10;
          S := S + '      role: ' + JsonText(Entry, 'role', DashText) + #13#10;
          if (EnabledValue = nil) or (EnabledValue.JSONType <> jtBoolean) then
            S := S + '      enabled: NOT_VERIFIED' + #13#10
          else
            S := S + '      enabled: ' + YesNo(EnabledValue.AsBoolean) + #13#10;
          S := S + '      ' + JsonText(Entry, 'description', DashText) + #13#10;
        end;
      end;
    finally
      Names.Free;
    end;
  end;

  Result := S;
end;

function DiagnosticsPanel(Data: TJSONData): UnicodeString;
var
  S: UnicodeString;
  Last: TJSONData;
  LastText: UnicodeString;
begin
  if Data = nil then
    Exit('Діагностика недоступна.' + #13#10);

  Last := FindData(Data, 'last_response_ms');
  if (Last = nil) or (Last.JSONType = jtNull) then
    LastText := DashText
  else
    LastText := IntToStr(Last.AsInteger) + ' мс';

  S := 'Діагностика' + #13#10;
  S := S + FactLine('Версія', JsonText(Data, 'server_version', DashText));
  S := S + FactLine('Запитів',
    IntToStr(JsonInt(Data, 'requests_total', 0)) + ' (збоїв: ' +
    IntToStr(JsonInt(Data, 'requests_failed', 0)) + ')');
  S := S + FactLine('Остання відповідь', LastText);
  S := S + FactLine('Конфігурація', JsonText(Data, 'config_path', DashText));
  Result := S;
end;

end.
