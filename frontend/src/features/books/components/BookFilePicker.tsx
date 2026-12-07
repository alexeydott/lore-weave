import { useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { FileUp } from 'lucide-react';

const FB2_ACCEPT = '.fb2,application/x-fictionbook+xml,text/xml,application/xml';

interface BookFilePickerProps {
  file: File | null;
  onChange: (file: File | null) => void;
  /** While an import is running the selection is frozen — clearing it mid-import would desync the job from the form. */
  disabled?: boolean;
}

/**
 * The "import a book file" field of the New-book dialog: a styled button in front of a
 * hidden input. It used to be the dialog's one native control, and "Choose File / No file
 * chosen" is browser chrome — rendered in the BROWSER's language, never the interface's.
 * The input itself stays as it was (same test id, same change event), so the upload path
 * and its tests are untouched.
 */
export function BookFilePicker({ file, onChange, disabled }: BookFilePickerProps) {
  const { t } = useTranslation('books');
  const inputRef = useRef<HTMLInputElement>(null);

  return (
    <div className="space-y-1.5">
      <label className="text-sm font-medium">{t('create.import_file')}</label>
      <input
        ref={inputRef}
        type="file"
        accept={FB2_ACCEPT}
        data-testid="book-fb2-import-input"
        className="hidden"
        disabled={disabled}
        onChange={(event) => onChange(event.target.files?.[0] ?? null)}
      />
      <div className="flex items-center gap-3">
        <button
          type="button"
          data-testid="book-fb2-import-choose"
          disabled={disabled}
          onClick={() => inputRef.current?.click()}
          className="inline-flex items-center gap-1.5 rounded-md border bg-background px-3 py-2 text-sm transition-colors hover:bg-accent disabled:opacity-50"
        >
          <FileUp className="h-3.5 w-3.5 shrink-0" />
          <span className="max-w-[16rem] truncate" data-testid="book-fb2-import-name">
            {file ? file.name : t('create.import_file_choose')}
          </span>
        </button>
        {file && (
          <button
            type="button"
            data-testid="book-fb2-import-clear"
            disabled={disabled}
            onClick={() => {
              // the same file can then be picked again: a native input fires no change for an unchanged selection
              if (inputRef.current) inputRef.current.value = '';
              onChange(null);
            }}
            className="text-xs text-muted-foreground transition-colors hover:text-foreground disabled:opacity-50"
          >
            {t('importChapters.remove')}
          </button>
        )}
      </div>
      {file && <p className="text-xs text-muted-foreground">{t('create.import_metadata_hint')}</p>}
    </div>
  );
}
