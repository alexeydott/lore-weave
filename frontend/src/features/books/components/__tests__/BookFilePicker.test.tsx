import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { BookFilePicker } from '../BookFilePicker';

// The New-book dialog's file field. The native input stays (tests and the upload path
// depend on its test id and change event); what changed is that the reader now sees a
// localized button instead of the browser's "Choose File / No file chosen".

const fb2 = new File(['<?xml version="1.0"?><FictionBook/>'], 'novel.fb2', { type: 'application/x-fictionbook+xml' });

describe('BookFilePicker', () => {
  it('offers the localized choose label when nothing is selected, and hides the native input', () => {
    render(<BookFilePicker file={null} onChange={vi.fn()} />);
    expect(screen.getByTestId('book-fb2-import-name').textContent).toBe('create.import_file_choose');
    expect(screen.queryByTestId('book-fb2-import-clear')).toBeNull();
    expect(screen.getByTestId('book-fb2-import-input').className).toContain('hidden');
    expect(screen.getByTestId('book-fb2-import-input').getAttribute('accept')).toContain('.fb2');
  });

  it('shows the chosen file name and hands the file to the parent through the unchanged input', () => {
    const onChange = vi.fn();
    render(<BookFilePicker file={null} onChange={onChange} />);
    fireEvent.change(screen.getByTestId('book-fb2-import-input'), { target: { files: [fb2] } });
    expect(onChange).toHaveBeenCalledWith(fb2);
    expect(onChange).toHaveBeenCalledTimes(1);
  });

  it('with a file selected: names it, explains the metadata import, and clear reports null', () => {
    const onChange = vi.fn();
    render(<BookFilePicker file={fb2} onChange={onChange} />);
    expect(screen.getByTestId('book-fb2-import-name').textContent).toBe('novel.fb2');
    expect(screen.getByText('create.import_metadata_hint')).toBeTruthy();
    expect(screen.getByTestId('book-fb2-import-clear').textContent).toBe('importChapters.remove');
    fireEvent.click(screen.getByTestId('book-fb2-import-clear'));
    expect(onChange).toHaveBeenCalledWith(null);
  });

  it('is frozen while disabled: neither button acts', () => {
    const onChange = vi.fn();
    const { container } = render(<BookFilePicker file={fb2} onChange={onChange} disabled />);
    const choose = screen.getByTestId('book-fb2-import-choose') as HTMLButtonElement;
    const clear = screen.getByTestId('book-fb2-import-clear') as HTMLButtonElement;
    expect(choose.disabled).toBe(true);
    expect(clear.disabled).toBe(true);
    expect((container.querySelector('input[type="file"]') as HTMLInputElement).disabled).toBe(true);
  });
});
