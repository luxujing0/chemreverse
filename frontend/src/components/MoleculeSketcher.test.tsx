import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { MoleculeSketcher } from './MoleculeSketcher';

function installEditor(mode: 'ready' | 'throws' | 'empty' = 'ready') {
  let value = '';
  let emit = () => {};
  const read = vi.fn((s: string) => {
    if (mode === 'throws') throw new Error();
    value = mode === 'empty' ? '' : s.replace(/^mol:/, '');
    emit();
  });
  window.JSApplet = {
    JSME: class {
      readMolFile = read;
      molFile = () => 'mol:' + value;
      smiles = () => value;
      reset = () => { value = ''; emit(); };
      setCallBack(_event: string, cb: (event: { src: { smiles: () => string } }) => void) {
        emit = () => cb({ src: this });
      }
    },
  };
  return { read, edit: (s: string) => act(() => { value = s; emit(); }) };
}

afterEach(() => {
  delete window.JSApplet;
  delete window.jsmeOnLoad;
  document.querySelector('script[src*="jsme.nocache.js"]')?.remove();
});

it('restores the latest draft once on delayed load and only publishes edits to the active learner', () => {
  const old = vi.fn(), current = vi.fn();
  const view = render(<MoleculeSketcher initialSmiles="CC" molBlock="mol:CC" onSmilesChange={old} />);
  view.rerender(<MoleculeSketcher initialSmiles="OCC" molBlock="mol:CCO" onSmilesChange={old} />);
  const editor = installEditor();
  act(() => window.jsmeOnLoad?.());
  expect(editor.read).toHaveBeenCalledWith('mol:CCO');
  expect(screen.getByText('OCC')).toBeInTheDocument();
  editor.edit('CCO');
  view.rerender(<MoleculeSketcher initialSmiles="OCC" molBlock="mol:CCO" onSmilesChange={current} />);
  expect(editor.read).toHaveBeenCalledTimes(1);
  editor.edit('CCN');
  expect(old).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: '清空画板' }));
  view.unmount();
  editor.edit('CCC');
  expect(current.mock.calls).toEqual([['CCN', 'mol:CCN'], ['']]);
});

it.each(['throws', 'empty'] as const)('preserves text if the import API %s', mode => {
  const editor = installEditor(mode);
  const update = vi.fn();
  render(<MoleculeSketcher initialSmiles="CO" molBlock="mol:CO" onSmilesChange={update} />);
  expect(screen.getByText(/未能恢复/)).toBeInTheDocument();
  editor.edit('');
  expect(update).not.toHaveBeenCalled();
  editor.edit('CN');
  expect(screen.queryByText(/未能恢复/)).toBeNull();
  expect(update).toHaveBeenCalledWith('CN', 'mol:CN');
});

it('waits for the matching 2D preview, keeps the submitted text on normalization, and clears stale drawings', () => {
  const editor = installEditor();
  const changed = vi.fn();
  const view = render(<MoleculeSketcher initialSmiles="OC" onSmilesChange={changed} />);
  expect(editor.read).not.toHaveBeenCalled();
  view.rerender(<MoleculeSketcher initialSmiles="OC" molBlock="mol:CO" onSmilesChange={changed} />);
  expect(editor.read).toHaveBeenCalledWith('mol:CO');
  expect(screen.getByText('OC')).toBeInTheDocument();
  editor.edit('CO');
  view.rerender(<MoleculeSketcher initialSmiles="CC(" molBlock={null} onSmilesChange={changed} />);
  expect(screen.getByText(/未能恢复/)).toBeInTheDocument();
  expect(screen.queryByText('OC')).toBeNull();
  view.rerender(<MoleculeSketcher initialSmiles="" onSmilesChange={changed} />);
  expect(screen.queryByText(/未能恢复/)).toBeNull();
  expect(changed).not.toHaveBeenCalled();
});

it('keeps blind drawing usable without a draft', () => {
  const editor = installEditor();
  const update = vi.fn();
  render(<MoleculeSketcher blind onSmilesChange={update} />);
  expect(editor.read).not.toHaveBeenCalled();
  editor.edit('C');
  expect(update).toHaveBeenCalledWith('C');
});

it('can retry a failed editor download after remount without losing the text draft', () => {
  const discarded = vi.fn(), active = vi.fn();
  const first = render(<MoleculeSketcher initialSmiles="C" molBlock="mol:C" onSmilesChange={discarded} />);
  const script = document.querySelector('script[src*="jsme.nocache.js"]')!;
  first.unmount();
  render(<MoleculeSketcher initialSmiles="CC" molBlock="mol:CC" onSmilesChange={active} />);
  fireEvent.error(script);
  expect(screen.getByText(/画板资源加载失败/)).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: '重试加载画板' }));
  expect(document.querySelector('script[src*="jsme.nocache.js"]')).not.toBe(script);
  const editor = installEditor();
  act(() => window.jsmeOnLoad?.());
  expect(editor.read.mock.calls).toEqual([['mol:CC']]);
  expect(discarded).not.toHaveBeenCalled();
  expect(active).not.toHaveBeenCalled();
});
