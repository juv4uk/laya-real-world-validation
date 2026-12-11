unit Schema_View;

{$mode objfpc}{$H+}
{$codepage utf8}

interface

uses
  fpjson;

procedure ShowSchemaView(Questions: TJSONData;
  const ChosenDomain, ChosenFailure: UnicodeString);

implementation

uses
  Objects, UApp, UViews, UDialogs, UMenus, Classes, SysUtils;

function JsonField(Parent: TJSONData; const Key: string): TJSONData;
begin
  Result := nil;
  if (Parent <> nil) and (Parent.JSONType = jtObject) then
    Result := TJSONObject(Parent).Find(Key);
end;

function JsonText(Parent: TJSONData; const Key: string;
  const DefaultValue: UnicodeString): UnicodeString;
var
  Value: TJSONData;
begin
  Value := JsonField(Parent, Key);
  if Value = nil then
    Exit(DefaultValue);
  if Value.JSONType = jtNull then
    Exit(DefaultValue);
  if Value.JSONType = jtString then
    Exit(UnicodeString(Value.AsString));
  Result := UnicodeString(Value.AsJSON);
end;

procedure AddWrapped(Lines: TStrings; const Value: UnicodeString;
  Width: Integer; const Prefix: UnicodeString);
var
  Rest, Part: UnicodeString;
  Cut, I: Integer;
begin
  Rest := StringReplace(Value, #13#10, ' ', [rfReplaceAll]);
  Rest := StringReplace(Rest, #13, ' ', [rfReplaceAll]);
  Rest := StringReplace(Rest, #10, ' ', [rfReplaceAll]);
  if Width < 8 then
    Width := 8;
  if Rest = '' then
  begin
    Lines.Add(Prefix);
    Exit;
  end;

  while Length(Rest) > Width do
  begin
    Cut := Width;
    for I := Width downto 1 do
      if Rest[I] = ' ' then
      begin
        Cut := I;
        Break;
      end;
    Part := Copy(Rest, 1, Cut);
    Lines.Add(Prefix + TrimRight(Part));
    Delete(Rest, 1, Cut);
    Rest := TrimLeft(Rest);
  end;
  Lines.Add(Prefix + Rest);
end;

procedure ShowSchemaView(Questions: TJSONData;
  const ChosenDomain, ChosenFailure: UnicodeString);
var
  DesktopRect, R: Objects.TRect;
  Dialog: PDialog;
  Scroll: PScrollBar;
  ListBox: PListBox;
  List: PUnicodeStringCollection;
  Lines: TStringList;
  Question, Criteria: TJSONData;
  I, J, W, H, X, Y: Integer;
  Key, Label_, Chosen, Kind, Instructions, Description, Marker: UnicodeString;
begin
  if (Questions = nil) or (Questions.JSONType <> jtObject) then
    Exit;

  Lines := TStringList.Create;
  try
    for I := 0 to TJSONObject(Questions).Count - 1 do
    begin
      Key := UnicodeString(TJSONObject(Questions).Names[I]);
      Question := TJSONObject(Questions).Items[I];

      if Key = 'domain' then
        Chosen := ChosenDomain
      else if Key = 'failure' then
        Chosen := ChosenFailure
      else
        Chosen := '';

      Lines.Add('');
      Lines.Add('=== ' + Key + ' ===');

      Kind := JsonText(Question, 'type', 'NOT_VERIFIED');
      Lines.Add('Тип: ' + Kind);

      Instructions := JsonText(Question, 'instructions', 'NOT_VERIFIED');
      AddWrapped(Lines, Instructions, 70, 'Інструкція: ');

      Criteria := JsonField(Question, 'criteria');
      if (Criteria = nil) or (Criteria.JSONType <> jtObject) then
      begin
        Lines.Add('Мітки: NOT_VERIFIED');
        Continue;
      end;

      Lines.Add('Мітки та описи:');
      for J := 0 to TJSONObject(Criteria).Count - 1 do
      begin
        Label_ := UnicodeString(TJSONObject(Criteria).Names[J]);
        if Label_ = Chosen then
          Marker := '[>] '
        else
          Marker := '[ ] ';

        Lines.Add(Marker + Label_);
        Description := UnicodeString(TJSONObject(Criteria).Items[J].AsString);
        AddWrapped(Lines, Description, 66, '    ');
      end;
    end;

    Desktop^.GetExtent(DesktopRect);
    W := DesktopRect.B.X - DesktopRect.A.X - 4;
    H := DesktopRect.B.Y - DesktopRect.A.Y - 4;
    if W > 84 then W := 84;
    if H > 26 then H := 26;
    if W < 36 then W := 36;
    if H < 12 then H := 12;
    X := DesktopRect.A.X + ((DesktopRect.B.X - DesktopRect.A.X) - W) div 2;
    Y := DesktopRect.A.Y + ((DesktopRect.B.Y - DesktopRect.A.Y) - H) div 2;
    if X < DesktopRect.A.X then X := DesktopRect.A.X;
    if Y < DesktopRect.A.Y then Y := DesktopRect.A.Y;

    R.Assign(X, Y, X + W, Y + H);
    Dialog := New(PDialog, Init(R, 'Схема запитань / GET /schema'));
    if Dialog = nil then
      Exit;

    R.Assign(W - 3, 2, W - 2, H - 4);
    Scroll := New(PScrollBar, Init(R));
    Dialog^.Insert(Scroll);

    R.Assign(2, 2, W - 3, H - 4);
    ListBox := New(PListBox, Init(R, 1, Scroll));
    Dialog^.Insert(ListBox);

    List := New(PUnicodeStringCollection, Init(Lines.Count + 1, 8));
    if List <> nil then
    begin
      for I := 0 to Lines.Count - 1 do
        List^.AtInsert(I, UnicodeString(Lines[I]));
      ListBox^.NewList(List);
    end;

    R.Assign((W - 14) div 2, H - 3, (W - 14) div 2 + 14, H - 1);
    Dialog^.Insert(New(PButton, Init(R, '~З~акрити', cmOK, bfDefault)));

    Desktop^.ExecView(Dialog);
    Dispose(Dialog, Done);
  finally
    Lines.Free;
  end;
end;

end.
