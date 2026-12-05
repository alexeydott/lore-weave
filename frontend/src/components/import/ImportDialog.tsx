import { useState, useRef, useCallback } from 'react';
import { Upload, X, CheckCircle2, AlertCircle, Loader2, FolderOpen, FileText } from 'lucide-react';
import { FormDialog } from '@/components/shared/FormDialog';
import { booksApi, ImportJob } from '@/features/books/api';
import { useImportEvents } from '@/hooks/useImportEvents';
import { useTranslation } from 'react-i18next';
import { ChapterImportReview } from './ChapterImportReview';
import { filterTxtFiles, readChapters, naturalCompare, type ParsedChapter } from './parseChapters';

interface ImportDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  bookId: string;
  onImported: () => void;
}

const ACCEPTED_EXTENSIONS = '.txt,.docx,.epub,.fb2';
const MAX_SIZE = 200 * 1024 * 1024; // 200 MB per doc file
const BULK_BATCH = 100; // chapters per bulk request (sequential → order preserved)

type ImportState = 'idle' | 'reading' | 'uploading' | 'processing' | 'completed' | 'failed';

export function ImportDialog({ open, onOpenChange, bookId, onImported }: ImportDialogProps) {
  // The whole dialog used to be hard-coded English (found in the 2026-12-05 RU
  // visual pass: "Import Chapters" / "Choose files" / "Cancel" under a Russian UI).
  const { t } = useTranslation('books');
  const tr = t as unknown as (key: string, opts?: Record<string, unknown>) => string;
  // Plain-text chapters go through the paginated review + bulk endpoint.
  const [parsed, setParsed] = useState<ParsedChapter[]>([]);
  // .docx/.epub/.fb2 keep the existing async per-file import-job flow.
  const [docFiles, setDocFiles] = useState<File[]>([]);
  const [importState, setImportState] = useState<ImportState>('idle');
  const [readProgress, setReadProgress] = useState({ done: 0, total: 0 });
  const [bulkProgress, setBulkProgress] = useState({ done: 0, total: 0 });
  const [uploadProgress, setUploadProgress] = useState(0);
  const [currentJob, setCurrentJob] = useState<ImportJob | null>(null);
  const [createdCount, setCreatedCount] = useState(0);
  const [skippedCount, setSkippedCount] = useState(0);
  const [error, setError] = useState('');
  const inputRef = useRef<HTMLInputElement>(null);
  const folderRef = useRef<HTMLInputElement | null>(null);

  const resolveRef = useRef<((job: ImportJob) => void) | null>(null);
  const rejectRef = useRef<((err: Error) => void) | null>(null);
  const activeJobIdRef = useRef<string | null>(null);
  const currentJobRef = useRef<ImportJob | null>(null);
  const jobPollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const token = (() => {
    try {
      return JSON.parse(localStorage.getItem('lw_auth') ?? '{}').accessToken ?? null;
    } catch {
      return null;
    }
  })();

  const handleWSEvent = useCallback(
    (event: { job_id: string; status: string; chapters_created: number; error?: string }) => {
      if (event.job_id !== activeJobIdRef.current) return;
      const updated = currentJobRef.current
        ? { ...currentJobRef.current, status: event.status as ImportJob['status'], chapters_created: event.chapters_created, error: event.error ?? null }
        : null;
      if (updated) {
        currentJobRef.current = updated;
        setCurrentJob(updated);
      }
      if (event.status === 'completed') {
        if (jobPollRef.current) clearInterval(jobPollRef.current);
        jobPollRef.current = null;
        if (updated) resolveRef.current?.(updated);
        resolveRef.current = null; rejectRef.current = null;
      } else if (event.status === 'failed') {
        if (jobPollRef.current) clearInterval(jobPollRef.current);
        jobPollRef.current = null;
        rejectRef.current?.(new Error(event.error || 'Import failed'));
        resolveRef.current = null; rejectRef.current = null;
      }
    },
    [],
  );
  useImportEvents(open ? token : null, handleWSEvent);

  const ingest = async (fileList: FileList | null) => {
    if (!fileList) return;
    const all = Array.from(fileList);
    const txt = filterTxtFiles(all);
    const docs = all.filter((f) => /\.(docx|epub|fb2)$/i.test(f.name) && f.size <= MAX_SIZE);
    setError('');
    if (docs.length) setDocFiles((prev) => {
      const seen = new Set(prev.map((f) => `${f.name}:${f.size}:${f.lastModified}`));
      return [...prev, ...docs.filter((f) => {
        const key = `${f.name}:${f.size}:${f.lastModified}`;
        if (seen.has(key)) return false;
        seen.add(key);
        return true;
      })];
    });
    if (txt.length) {
      setImportState('reading');
      setReadProgress({ done: 0, total: txt.length });
      try {
        const rows = await readChapters(txt, (done, total) => setReadProgress({ done, total }));
        // Append + keep globally natural-sorted by filename across batches.
        setParsed((prev) => [...prev, ...rows].sort((a, b) => naturalCompare(a.filename, b.filename)));
      } catch (e) {
        setError(t('importChapters.err_read', { message: (e as Error).message }));
      } finally {
        setImportState('idle');
      }
    }
  };

  const setIncluded = (id: string, included: boolean) =>
    setParsed((prev) => prev.map((c) => (c.id === id ? { ...c, included } : c)));
  const setTitle = (id: string, title: string) =>
    setParsed((prev) => prev.map((c) => (c.id === id ? { ...c, title } : c)));
  const setAllIncluded = (included: boolean) =>
    setParsed((prev) => prev.map((c) => ({ ...c, included })));

  const includedChapters = parsed.filter((c) => c.included);
  const totalToImport = includedChapters.length + docFiles.length;

  const handleImport = async () => {
    if (!token) { setError(t('importChapters.err_not_auth')); return; }
    if (totalToImport === 0) { setError(t('importChapters.err_nothing')); return; }
    setError('');
    let created = 0;
    let skipped = 0;
    const errors: string[] = [];

    // 1) Bulk plain-text chapters — sequential batches preserve order.
    if (includedChapters.length > 0) {
      setImportState('uploading');
      setBulkProgress({ done: 0, total: includedChapters.length });
      for (let i = 0; i < includedChapters.length; i += BULK_BATCH) {
        const batch = includedChapters.slice(i, i + BULK_BATCH).map((c) => ({
          original_filename: c.filename,
          content: c.content,
          title: c.title.trim() || undefined,
        }));
        try {
          const res = await booksApi.bulkCreateChapters(token, bookId, batch);
          created += res.chapters_created;
          skipped += res.skipped_existing ?? 0;
          setBulkProgress({ done: Math.min(i + batch.length, includedChapters.length), total: includedChapters.length });
        } catch (e) {
          errors.push(t('importChapters.err_batch', { n: i / BULK_BATCH + 1, message: (e as Error).message }));
          break; // stop on first batch error (order integrity)
        }
      }
    }

    // 2) .docx/.epub/.fb2 — existing async per-file import jobs.
    for (const file of docFiles) {
      try {
        setImportState('uploading');
        setUploadProgress(0);
        const job = await booksApi.startImport(token, bookId, file, 'auto', (pct) => setUploadProgress(pct));
        setCurrentJob(job);
        currentJobRef.current = job;
        setImportState('processing');
        activeJobIdRef.current = job.id;
        const finalJob = await new Promise<ImportJob>((resolve, reject) => {
          resolveRef.current = resolve; rejectRef.current = reject;
          jobPollRef.current = setInterval(async () => {
            try {
              const updated = await booksApi.getImportJob(token, bookId, job.id);
              currentJobRef.current = updated;
              setCurrentJob(updated);
              if (updated.status === 'completed' || updated.status === 'completed_with_warnings') {
                if (jobPollRef.current) clearInterval(jobPollRef.current);
                jobPollRef.current = null;
                resolveRef.current?.(updated); resolveRef.current = null; rejectRef.current = null;
              } else if (updated.status === 'failed') {
                if (jobPollRef.current) clearInterval(jobPollRef.current);
                jobPollRef.current = null;
                rejectRef.current?.(new Error(updated.error || 'Import failed')); resolveRef.current = null; rejectRef.current = null;
              }
            } catch { /* keep polling */ }
          }, 5000);
        });
        created += finalJob.chapters_created;
        activeJobIdRef.current = null;
        currentJobRef.current = null;
      } catch (e) {
        errors.push(t('importChapters.err_file', { file: file.name, message: (e as Error).message }));
      }
    }

    setCreatedCount(created);
    setSkippedCount(skipped);
    if (errors.length > 0) { setImportState('failed'); setError(errors.join('\n')); }
    else { setImportState('completed'); onImported(); }
  };

  const handleClose = () => {
    if (importState === 'reading' || importState === 'uploading' || importState === 'processing') return;
    setParsed([]); setDocFiles([]); setImportState('idle');
    setReadProgress({ done: 0, total: 0 }); setBulkProgress({ done: 0, total: 0 });
    setUploadProgress(0); setCurrentJob(null); setCreatedCount(0); setSkippedCount(0); setError('');
    activeJobIdRef.current = null;
    currentJobRef.current = null;
    if (jobPollRef.current) clearInterval(jobPollRef.current);
    jobPollRef.current = null;
    onOpenChange(false);
  };

  const isBusy = importState === 'reading' || importState === 'uploading' || importState === 'processing';
  const hasSelection = parsed.length > 0 || docFiles.length > 0;

  return (
    <FormDialog
      open={open}
      onOpenChange={handleClose}
      title={t('importChapters.title')}
      description={t('importChapters.description')}
      footer={
        <>
          <button type="button" onClick={handleClose} disabled={isBusy}
            className="rounded-md border px-4 py-2 text-sm font-medium hover:bg-secondary disabled:opacity-50">
            {importState === 'completed' ? t('importChapters.close') : t('importChapters.cancel')}
          </button>
          {importState !== 'completed' && (
            <button type="button" onClick={() => void handleImport()} disabled={!hasSelection || isBusy || totalToImport === 0}
              className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90 disabled:opacity-50">
              {isBusy ? t('importChapters.working') : t('importChapters.import_button', { count: totalToImport })}
            </button>
          )}
        </>
      }
    >
      <div className="space-y-4">
        {error && (
          <div className="flex items-start gap-2 rounded-md border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm text-destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 flex-shrink-0" />
            <span className="whitespace-pre-wrap">{error}</span>
          </div>
        )}

        {importState === 'completed' && (
          <div className="flex items-center gap-2 rounded-md border border-green-500/30 bg-green-500/5 px-3 py-2 text-sm text-green-700 dark:text-green-400">
            <CheckCircle2 className="h-4 w-4 flex-shrink-0" />
            <span>
              {t('importChapters.complete', { count: createdCount })}
              {skippedCount > 0 ? ` · ${t('importChapters.skipped', { count: skippedCount })}` : ''}
            </span>
          </div>
        )}

        {/* Pickers */}
        {!isBusy && importState !== 'completed' && (
          <div
            onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); }}
            onDrop={(e) => { e.preventDefault(); e.stopPropagation(); void ingest(e.dataTransfer.files); }}
            className="flex flex-col items-center justify-center gap-3 rounded-lg border-2 border-dashed py-6"
          >
            <Upload className="h-7 w-7 text-muted-foreground/40" />
            <p className="text-xs text-muted-foreground">{t('importChapters.drop_hint')}</p>
            <div className="flex gap-2">
              <button type="button" onClick={() => inputRef.current?.click()}
                className="inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium hover:bg-secondary">
                <FileText className="h-3.5 w-3.5" /> {t('importChapters.choose_files')}
              </button>
              <button type="button" onClick={() => folderRef.current?.click()}
                className="inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium hover:bg-secondary">
                <FolderOpen className="h-3.5 w-3.5" /> {t('importChapters.choose_folder')}
              </button>
            </div>
            <p className="text-[10px] text-muted-foreground/60">{t('importChapters.formats')}</p>
          </div>
        )}

        {/* Reading progress */}
        {importState === 'reading' && (
          <ProgressBar label={t('importChapters.reading', { done: readProgress.done, total: readProgress.total })}
            pct={readProgress.total ? (readProgress.done / readProgress.total) * 100 : 0} />
        )}

        {/* Plain-text review */}
        {importState !== 'completed' && parsed.length > 0 && (
          <ChapterImportReview
            chapters={parsed}
            onSetIncluded={setIncluded}
            onSetTitle={setTitle}
            onSetAllIncluded={setAllIncluded}
          />
        )}

        {/* Async document files (docx/epub/fb2) */}
        {importState !== 'completed' && docFiles.length > 0 && (
          <div className="space-y-1 rounded-lg border p-2">
            {docFiles.map((f, i) => (
              <div key={`${f.name}-${i}`} className="flex items-center gap-3 rounded px-3 py-1.5 text-xs">
                <span>{/\.(epub|fb2)$/i.test(f.name) ? '📖' : '📄'}</span>
                <span className="min-w-0 flex-1 truncate">{f.name}</span>
                {!isBusy && (
                  <button type="button" title={t('importChapters.remove')} onClick={() => setDocFiles((p) => p.filter((_, j) => j !== i))}
                    className="rounded p-1 text-muted-foreground hover:text-foreground"><X className="h-3 w-3" /></button>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Import progress */}
        {(importState === 'uploading' || importState === 'processing') && (
          <div className="space-y-2">
            {bulkProgress.total > 0 && (
              <ProgressBar label={t('importChapters.importing', { done: bulkProgress.done, total: bulkProgress.total })}
                pct={(bulkProgress.done / bulkProgress.total) * 100} />
            )}
            {docFiles.length > 0 && (
              <ProgressBar
                label={importProgressLabel(tr, importState, uploadProgress, currentJob)}
                pct={importProgressPercent(importState, uploadProgress, currentJob)}
              />
            )}
          </div>
        )}

        <input ref={inputRef} type="file" accept={ACCEPTED_EXTENSIONS} multiple className="hidden"
          title={t('importChapters.sel_files')} onChange={(e) => { void ingest(e.target.files); if (inputRef.current) inputRef.current.value = ''; }} />
        {/* Folder picker — webkitdirectory set via ref to avoid TS prop typing */}
        <input ref={(el) => { if (el) { el.setAttribute('webkitdirectory', ''); el.setAttribute('directory', ''); } folderRef.current = el; }}
          type="file" multiple className="hidden" title={t('importChapters.sel_folder')}
          onChange={(e) => { void ingest(e.target.files); if (folderRef.current) folderRef.current.value = ''; }} />
      </div>
    </FormDialog>
  );
}

type Translate = (key: string, opts?: Record<string, unknown>) => string;

function importProgressLabel(t: Translate, state: ImportState, uploadProgress: number, job: ImportJob | null): string {
  if (state === 'uploading') return t('importChapters.uploading', { pct: uploadProgress });
  if (job?.status === 'queued' || job?.status === 'pending') return t('importChapters.waiting');
  if (job?.current_item?.title) return t('importChapters.importing_title', { title: job.current_item.title });
  if (job?.progress_total) return t('importChapters.importing', { done: job.progress_completed ?? 0, total: job.progress_total });
  return t('importChapters.converting');
}

function importProgressPercent(state: ImportState, uploadProgress: number, job: ImportJob | null): number {
  if (state === 'uploading') return uploadProgress;
  if (!job?.progress_total) return 0;
  return Math.min(100, Math.round(((job.progress_completed ?? 0) / job.progress_total) * 100));
}

function ProgressBar({ label, pct }: { label: string; pct: number }) {
  return (
    <div className="space-y-1">
      <div className="flex items-center gap-2 text-xs text-muted-foreground">
        <Loader2 className="h-3.5 w-3.5 animate-spin" /> <span>{label}</span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-secondary">
        <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${Math.min(100, pct)}%` }} />
      </div>
    </div>
  );
}
