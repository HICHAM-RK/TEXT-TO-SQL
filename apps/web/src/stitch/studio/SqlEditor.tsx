import {useEffect, useRef, type RefObject} from 'react';
import {EditorState, Compartment} from '@codemirror/state';
import {EditorView, keymap, lineNumbers, placeholder} from '@codemirror/view';
import {history, historyKeymap, defaultKeymap} from '@codemirror/commands';
import {sql} from '@codemirror/lang-sql';
import {autocompletion, completionKeymap} from '@codemirror/autocomplete';
import {syntaxHighlighting, HighlightStyle} from '@codemirror/language';
import {tags} from '@lezer/highlight';
import {VStack} from '@astryxdesign/core/Layout';
import type {CsvSourceResponse} from '../../api';

type Props = {
  initial: string;
  onChange: (sql: string) => void;
  source: CsvSourceResponse;
  view: RefObject<EditorView | null>;
  locked: boolean;
};
const syntax = HighlightStyle.define([
  {tag: tags.keyword, color: 'var(--stitch-icon-blue)'},
  {tag: [tags.string, tags.number], color: 'var(--stitch-error)'},
  {tag: tags.function(tags.variableName), color: 'var(--stitch-success)'},
  {tag: tags.lineComment, color: 'var(--color-text-secondary)'},
]);
const editorTheme = EditorView.theme({
  '&': {fontSize: '0.86rem', background: 'var(--color-background-surface)'},
  '.cm-scroller': {
    fontFamily: 'var(--schema-mono)',
    lineHeight: '1.65',
    overflow: 'auto',
    height: 'var(--studio-editor-height)',
  },
  '.cm-gutters': {background: 'transparent', border: 'none', color: 'var(--color-text-secondary)'},
  '.cm-content,.cm-gutter': {paddingBlock: 'var(--spacing-4)'},
  '.cm-line': {paddingInline: 'var(--spacing-2)'},
  '&.cm-focused': {outline: 'thin solid var(--stitch-chart-blue)'},
});
export function SqlEditor({initial, onChange, source, view: viewRef, locked}: Props) {
  const host = useRef<HTMLElement>(null);
  const initialText = useRef(initial);
  const change = useRef(onChange);
  const editable = useRef(new Compartment());
  useEffect(() => {
    change.current = onChange;
  }, [onChange]);
  useEffect(() => {
    if (!host.current) return;
    const schema = Object.fromEntries(
      source.catalog.relations.map((t) => [t.name, t.fields.map((f) => f.name)]),
    );
    const editor = new EditorView({
      parent: host.current,
      state: EditorState.create({
        doc: initialText.current,
        extensions: [
          lineNumbers(),
          history(),
          sql({schema, defaultTable: source.catalog.relations[0]?.name}),
          autocompletion({activateOnTyping: false}),
          keymap.of([...completionKeymap, ...historyKeymap, ...defaultKeymap]),
          editorTheme,
          syntaxHighlighting(syntax),
          placeholder('Write a SELECT query…'),
          EditorView.lineWrapping,
          EditorView.contentAttributes.of({
            'aria-label': 'SQL editor',
            'aria-multiline': 'true',
            role: 'textbox',
            spellcheck: 'false',
          }),
          editable.current.of(EditorState.readOnly.of(false)),
          EditorView.updateListener.of((update) => {
            if (update.docChanged) change.current(update.state.doc.toString());
          }),
        ],
      }),
    });
    editor.scrollDOM.tabIndex = 0;
    editor.scrollDOM.setAttribute('aria-label', 'SQL editor viewport');
    viewRef.current = editor;
    return () => {
      editor.destroy();
      viewRef.current = null;
    };
  }, [source, viewRef]);
  useEffect(() => {
    viewRef.current?.dispatch({
      effects: editable.current.reconfigure([
        EditorState.readOnly.of(locked),
        EditorView.editable.of(!locked),
      ]),
    });
  }, [locked, viewRef]);
  return <VStack ref={host as RefObject<HTMLDivElement>} style={{minWidth: 0}} />;
}
