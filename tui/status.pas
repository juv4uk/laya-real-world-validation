// Vyshnia Terminal — панель стану бекенда.
//
// Показує ВСІ поля /health, а не лише ті, що вміщалися раніше. Ключове
// поле — load_error: коли завантаження падає, користувач мусить бачити
// причину, а не саме лише «не завантажилось».
//
// Дані сюди приходять уже розібраними: JSON читає laya-tui.pas, щоб
// знання про формат API жило в одному місці.
unit StatusView;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  Classes;

// Формує рядки панелі стану. Кожен рядок — «Підпис: значення».
// Health — розібраний обʼєкт /health (може бути nil, тоді повертається
// пояснення замість вигаданих значень).
function BuildStatusLines(const Online, HasError: Boolean;
  const ErrorText, Device, DefaultProfile: string; AutoLoad: Boolean;
  MaxLoaded, LoadedCount, RegisteredCount, ProfileCount: Integer;
  const AutoTaskDetection: Boolean): TStringList;

// Формує деталі прогнозу: профіль, час, розмір.
function BuildPredictionLines(const Profile: string; ElapsedMs: Int64;
  ResponseBytes: Integer): TStringList;

implementation

uses
  SysUtils;

function YesNo(const Value: Boolean): string;
begin
  if Value then
    Result := 'так'
  else
    Result := 'ні';
end;

function BuildStatusLines(const Online, HasError: Boolean;
  const ErrorText, Device, DefaultProfile: string; AutoLoad: Boolean;
  MaxLoaded, LoadedCount, RegisteredCount, ProfileCount: Integer;
  const AutoTaskDetection: Boolean): TStringList;
begin
  Result := TStringList.Create;
  if not Online then
  begin
    Result.Add('Стан: бекенд не відповів');
    Result.Add('Перевір, чи запущено serve_profiles.py.');
    Exit;
  end;

  Result.Add('Пристрій:        ' + Device);
  Result.Add(Format('У памʼяті:       %d / %d', [LoadedCount, MaxLoaded]));
  Result.Add('Типовий:         ' + DefaultProfile);
  Result.Add('Автозавантаж.:   ' + YesNo(AutoLoad));
  Result.Add(Format('Зареєстровано:   %d', [RegisteredCount]));
  Result.Add(Format('Профілів:        %d', [ProfileCount]));
  Result.Add('Автовизначення:  ' + YesNo(AutoTaskDetection));
  if HasError then
  begin
    Result.Add('');
    Result.Add('ПОМИЛКА ЗАВАНТАЖЕННЯ:');
    Result.Add('  ' + ErrorText);
  end
  else
    Result.Add('Помилка:         —');
end;

function BuildPredictionLines(const Profile: string; ElapsedMs: Int64;
  ResponseBytes: Integer): TStringList;
begin
  Result := TStringList.Create;
  Result.Add('Профіль:         ' + Profile);
  Result.Add(Format('Час відповіді:   %d мс', [ElapsedMs]));
  Result.Add(Format('Розмір:          %d байт', [ResponseBytes]));
end;

end.
