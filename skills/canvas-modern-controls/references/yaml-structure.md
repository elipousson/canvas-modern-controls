# pa.yaml structure

Checked against `pa.schema.yaml` (v3.0) and
[Source code files for canvas apps](https://learn.microsoft.com/en-us/power-apps/maker/canvas-apps/power-apps-yaml).
Formula text rules: [yaml-formula-grammar](https://github.com/microsoft/Power-Fx/blob/main/docs/yaml-formula-grammar.md).

## Files and top-level keys

Source lives in `src/`: `App.pa.yaml`, one `<Screen Name>.pa.yaml` per screen,
`Component/<Name>.pa.yaml`. Learn calls these read-only review files for Studio
apps (Studio ignores outside edits on load); external editing is supported through
[Git integration](https://learn.microsoft.com/en-us/power-platform/alm/git-integration/overview).
Pasting a screen or control snippet into Studio is the usual way to apply generated YAML.

Allowed top-level keys (nothing else): `App`, `Screens`, `ComponentDefinitions`,
`DataSources`, `EditorState`. A pasted fragment can also be a bare list of controls.

## Controls

```yaml
- con_Header:                       # unique name; list order is z-order (first = bottom)
    Control: GroupContainer@1.5.0   # required; @x.y.z pins a version, omit for latest
    Variant: AutoLayout             # optional; picks a variant of the control
    Group: Header                   # optional Studio group name
    Properties:
      Fill: =App.Theme.Colors.Background1
    Children: []
```

`Control` and `Variant` take literal text, not formulas. Built-in type ids look
like `Name@1.2.3` or `Classic/Name@1.2.3`; code components (PCF) use
`publisher_Namespace.ClassName`. Child `X`/`Y` are relative to the parent container.

## Component definitions

```yaml
ComponentDefinitions:
  cmp_LabelledInput:
    DefinitionType: CanvasComponent
    Description: A text input with a label.
    CustomProperties:
      Label:      { PropertyKind: Input,  DataType: Text, Default: ="" }
      Value:      { PropertyKind: Output, DataType: Text }
      OnChanged:  { PropertyKind: Event,  ReturnType: None, Default: =false }
    Properties:
      Value: =txt_Value_cmp_LabelledInput.Text
    Children:
      - txt_Value_cmp_LabelledInput:
          Control: ModernTextInput@1.1.2
          Properties:
            AccessibleLabel: ="Value"
```

- `PropertyKind`: `Input`, `Output`, `InputFunction`, `OutputFunction`, `Event`, `Action`.
- `DataType`: `Text`, `Number`, `Boolean`, `DateAndTime`, `Color`, `Currency`, `Record`, `Table`, `Image`, `VideoOrAudio`, `Screen`.
- `Event`, `Action` and the function kinds need `ReturnType` (a data type, or `None` for void). `Input` and `Event` need a non-empty `Default` (PA2231); no `UpdateContext` or `loc*` inside components. See `formulas-and-components.md`.

## Data sources

`DataSources` entries have `Type: Table` (with `Parameters`) or `Type: Actions`
(with `ConnectorId`). Studio normally manages them; add connections in Studio
rather than hand-writing them.

## Editor state

`EditorState` holds `ScreensOrder` and `ComponentDefinitionsOrder`. Leave it alone when
generating a single screen.
