unit status;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  UViews, UDialogs, UApp, Classes, SysUtils, fpjson;

function BuildHealthSummary(Health: TJSONData): UnicodeString;
procedure ShowProfileDetails(Health: TJSONData; const ProfileName: UnicodeString);
var
  Details, ProfileData, Value: TJSONData;
  R: Objects.TRect;
  Dialog: PDialog;
  Scroll: PScrollBar;
  ListBox: PListBox;
  List: PUnicodeStringCollection;
  Count, I: Integer;
  Name: UnicodeString;
begin
  Details := FindField(Health, 'profile_details');

  R.Assign(3, 1, 77, 23);
  Dialog := New(PDialog, Init(R, 'Метадані всіх профілів Laya'));
  if Dialog = nil then Exit;

  R.Assign(2, 2, 71, 3);
  Dialog^.Insert(New(PStaticText, Init(R,
    'Джерело: GET /health → profiles.yaml. Вибраний профіль позначено.')));

  R.Assign(72, 3, 73, 18);
  Scroll := New(PScrollBar, Init(R));
  R.Assign(2, 3, 72, 18);
  ListBox := New(PListBox, Init(R, 1, Scroll));
  Dialog^.Insert(Scroll);
  Dialog^.Insert(ListBox);

  List := New(PUnicodeStringCollection, Init(32, 12));
  if List <> nil then
  begin
    Count := 0;
    if (Details = nil) or (Details.JSONType <> jtObject) then
      AppendWrapped(List, Count,
        'NOT_VERIFIED: /health не повернув profile_details.', 66)
    else
      for I := 0 to TJSONObject(Details).Count - 1 do
      begin
        Name := UnicodeString(TJSONObject(Details).Names[I]);
        ProfileData := TJSONObject(Details).Items[I];
        if Name = ProfileName then
          AppendWrapped(List, Count, '=== ' + Name + ' [ВИБРАНИЙ] ===', 66)
        else
          AppendWrapped(List, Count, '=== ' + Name + ' ===', 66);
        AppendWrapped(List, Count, 'Джерело: ' +
          FieldText(ProfileData, 'source', 'NOT_VERIFIED'), 66);
        AppendWrapped(List, Count, 'Роль: ' +
          FieldText(ProfileData, 'role', 'NOT_VERIFIED'), 66);
        AppendWrapped(List, Count, 'Увімкнено: ' +
          FieldText(ProfileData, 'enabled', 'NOT_VERIFIED'), 66);
        AppendWrapped(List, Count, 'Опис:', 66);
        AppendWrapped(List, Count,
          FieldText(ProfileData, 'description', 'NOT_VERIFIED'), 66);
        AddLine(List, Count, '');
      end;
    ListBox^.NewList(List);
  end;

  R.Assign(29, 19, 45, 21);
  Dialog^.Insert(New(PButton, Init(R, '~З~акрити', cmOK, bfDefault)));
  Desktop^.ExecView(Dialog);
  Dispose(Dialog, Done);
end;

end.
