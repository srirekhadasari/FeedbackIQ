import { useRef, useState } from 'react';
import * as XLSX from 'xlsx';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  FileSpreadsheet,
  Play,
  Sparkles,
  Upload,
} from 'lucide-react';
import ChartCard from '../../components/ChartCard';
import { analysisService } from '../../services/analysisService';
import { feedbackService } from '../../services/feedbackService';

const TARGET_FIELDS = [
  { key: 'feedback_text', label: 'Feedback Text (Required)', candidates: ['feedback_text', 'feedback', 'comment', 'review', 'text', 'message', 'body', 'description'] },
  { key: 'feedback_id', label: 'Feedback ID', candidates: ['feedback_id', 'id', 'ticket_id', 'review_id'] },
  { key: 'customer_id', label: 'Customer ID', candidates: ['customer_id', 'user_id', 'client_id', 'customer', 'email'] },
  { key: 'date', label: 'Date / Timestamp', candidates: ['date', 'created_at', 'timestamp', 'submitted_at', 'time'] },
  { key: 'source', label: 'Source / Channel', candidates: ['source', 'channel', 'platform', 'origin'] },
  { key: 'product', label: 'Product / Area', candidates: ['product', 'feature', 'category', 'plan', 'app'] },
];

function parseCsvLine(line) {
  const result = [];
  let current = '';
  let inQuotes = false;
  for (let i = 0; i < line.length; i += 1) {
    const char = line[i];
    if (char === '"') {
      if (inQuotes && line[i + 1] === '"') {
        current += '"';
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (char === ',' && !inQuotes) {
      result.push(current.trim());
      current = '';
    } else {
      current += char;
    }
  }
  result.push(current.trim());
  return result;
}

function autoDetectMapping(headers) {
  const lowerHeaders = headers.map((h) => h.toLowerCase().trim());
  const mapping = {};
  TARGET_FIELDS.forEach((field) => {
    const foundIdx = lowerHeaders.findIndex((h) => field.candidates.includes(h));
    if (foundIdx !== -1) {
      mapping[field.key] = headers[foundIdx];
    } else {
      mapping[field.key] = '';
    }
  });
  return mapping;
}

export default function UploadFeedback() {
  const navigate = useNavigate();
  const inputRef = useRef(null);

  const [dragOver, setDragOver] = useState(false);
  const [file, setFile] = useState(null);
  const [headers, setHeaders] = useState([]);
  const [previewRows, setPreviewRows] = useState([]);
  const [totalEstimatedRows, setTotalEstimatedRows] = useState(0);
  const [mapping, setMapping] = useState({});

  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [analyzing, setAnalyzing] = useState(false);
  const [uploadResult, setUploadResult] = useState(null);
  const [analysisResult, setAnalysisResult] = useState(null);
  const [error, setError] = useState('');

  const handleFileSelected = async (selectedFile) => {
    setError('');
    setUploadResult(null);
    setAnalysisResult(null);

    if (!selectedFile) return;
    const lowerName = selectedFile.name.toLowerCase();
    const isCsv = lowerName.endsWith('.csv');
    const isExcel = lowerName.endsWith('.xlsx') || lowerName.endsWith('.xls');
    if (!isCsv && !isExcel) {
      setError('Invalid file format. Please upload a .csv, .xlsx, or .xls file.');
      return;
    }
    if (selectedFile.size === 0) {
      setError('The selected file is empty.');
      return;
    }
    if (isExcel) {
      try {
        const buffer = await selectedFile.arrayBuffer();
        const workbook = XLSX.read(buffer, { type: 'array' });
        const firstSheetName = workbook.SheetNames[0];
        if (!firstSheetName) {
          setError('The Excel file contains no worksheets.');
          return;
        }
        const sheet = workbook.Sheets[firstSheetName];
        const rawRows = XLSX.utils.sheet_to_json(sheet, { header: 1, defval: '' });
        const nonEmptyRows = rawRows.filter(
          (row) => Array.isArray(row) && row.some((cell) => String(cell ?? '').trim().length > 0)
        );
        if (nonEmptyRows.length < 2) {
          setError('Excel sheet must contain a header row and at least one feedback row.');
          return;
        }
        const parsedHeaders = nonEmptyRows[0].map((h) => String(h ?? '').trim());
        const rows = nonEmptyRows.slice(1, 7).map((cols) => {
          const rowObj = {};
          parsedHeaders.forEach((h, idx) => {
            rowObj[h] = String(cols[idx] ?? '');
          });
          return rowObj;
        });
        setFile(selectedFile);
        setHeaders(parsedHeaders);
        setPreviewRows(rows);
        setTotalEstimatedRows(nonEmptyRows.length - 1);
        setMapping(autoDetectMapping(parsedHeaders));
      } catch {
        setError('Unable to read the selected Excel file. Please ensure it is a valid .xlsx or .xls file.');
      }
      return;
    }

    try {
      const text = await selectedFile.text();
      const lines = text.split(/\r?\n/).filter((l) => l.trim().length > 0);
      if (lines.length < 2) {
        setError('CSV must contain a header row and at least one feedback row.');
        return;
      }

      const parsedHeaders = parseCsvLine(lines[0]);
      if (parsedHeaders.length === 0) {
        setError('Could not detect CSV column headers.');
        return;
      }

      const rows = lines.slice(1, 7).map((line) => {
        const cols = parseCsvLine(line);
        const obj = {};
        parsedHeaders.forEach((h, idx) => {
          obj[h] = cols[idx] ?? '';
        });
        return obj;
      });

      setFile(selectedFile);
      setHeaders(parsedHeaders);
      setPreviewRows(rows);
      setTotalEstimatedRows(lines.length - 1);
      setMapping(autoDetectMapping(parsedHeaders));
    } catch {
      setError('Unable to read CSV file. Please verify file encoding (UTF-8).');
    }
  };

  const handleUpload = async () => {
    setError('');
    if (!file) {
      setError('Please select a CSV file first.');
      return;
    }
    if (!mapping.feedback_text) {
      setError('Please map a column to "Feedback Text" before uploading.');
      return;
    }

    setUploading(true);
    setProgress(25);
    try {
      const timer = setInterval(() => {
        setProgress((p) => (p < 85 ? p + 12 : p));
      }, 200);

      const res = await feedbackService.uploadCsv(file, mapping);
      clearInterval(timer);
      setProgress(100);
      setUploadResult(res);
    } catch (err) {
      setProgress(0);
      setError(err.message || 'CSV upload failed.');
    } finally {
      setUploading(false);
    }
  };

  const handleRunAnalysis = async () => {
    if (!uploadResult?.dataset_id) return;
    setAnalyzing(true);
    setError('');
    try {
      const res = await analysisService.runAnalysis({
        dataset_id: uploadResult.dataset_id,
      });
      setAnalysisResult(res);
    } catch (err) {
      setError(err.message || 'AI analysis failed.');
    } finally {
      setAnalyzing(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>
      <div className="page-header">
        <div>
          <h1>Upload Customer Feedback</h1>
          <p>
            Import CSV files from support tickets, customer surveys, app reviews, or web forms. Map columns flexibly and run Groq AI synthesis.
          </p>
        </div>
      </div>

      {error ? (
        <div className="alert alert-error" role="alert">
          <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 1 }} />
          <span>{error}</span>
        </div>
      ) : null}

      {uploadResult ? (
        <div className="alert alert-success">
          <CheckCircle2 size={18} style={{ flexShrink: 0, marginTop: 1 }} />
          <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
            <span>
              Uploaded <strong>{uploadResult.rows_imported}</strong> feedback records from{' '}
              <strong>{uploadResult.filename}</strong> (Dataset #{uploadResult.dataset_id}).
            </span>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={handleRunAnalysis}
              disabled={analyzing}
            >
              <Play size={14} />
              <span>{analyzing ? 'Running Groq AI Analysis...' : 'Run AI Analysis Now'}</span>
            </button>
          </div>
        </div>
      ) : null}

      {analysisResult ? (
        <div className="alert alert-info">
          <Sparkles size={18} style={{ flexShrink: 0, marginTop: 1 }} />
          <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
            <span>
              Analysis complete ({analysisResult.analyzed_count} records processed via{' '}
              <strong>{analysisResult.provider || 'Groq'}</strong>). Hindsight memory status:{' '}
              <strong>{analysisResult.hindsight_status || 'checked'}</strong>.
            </span>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => navigate('/dashboard')}
            >
              View Dashboard
            </button>
          </div>
        </div>
      ) : null}

      {/* Drag and Drop Area */}
      <ChartCard
        title="1. Select CSV File"
        subtitle="Recommended columns: feedback_text, date, source, product, feedback_id, customer_id"
      >
        <div
          className={`dropzone ${dragOver ? 'drag-over' : ''}`}
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragOver(false);
            handleFileSelected(e.dataTransfer.files?.[0]);
          }}
          onClick={() => inputRef.current?.click()}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".csv,text/csv,.xlsx,.xls,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/vnd.ms-excel"
            style={{ display: 'none' }}
            onChange={(e) => handleFileSelected(e.target.files?.[0])}
          />
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10 }}>
            <div
              style={{
                width: 48,
                height: 48,
                borderRadius: 12,
                background: 'var(--color-primary-soft)',
                color: 'var(--color-primary)',
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <Upload size={22} />
            </div>
            <div style={{ fontWeight: 600, fontSize: 15 }}>
              {file ? file.name : 'Drag & drop your CSV file here, or click to browse'}
            </div>
            <div style={{ fontSize: 13, color: 'var(--color-text-muted)' }}>
              {file
                ? `${(file.size / 1024).toFixed(1)} KB • ~${totalEstimatedRows} rows detected`
                : 'Supports any UTF-8 CSV file with custom column headers'}
            </div>
          </div>
        </div>

        {uploading || progress > 0 ? (
          <div style={{ marginTop: 14 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12.5, marginBottom: 6 }}>
              <span>{uploading ? 'Uploading and validating rows...' : 'Upload complete'}</span>
              <span className="mono">{progress}%</span>
            </div>
            <div className="progress-track">
              <div className="progress-fill" style={{ width: `${progress}%`, background: '#4F46E5' }} />
            </div>
          </div>
        ) : null}
      </ChartCard>

      {/* Column Mapping + Preview */}
      {headers.length > 0 ? (
        <>
          <ChartCard
            title="2. Column Mapping & Validation"
            subtitle="Match your CSV headers to FeedbackIQ fields. Only Feedback Text is mandatory."
            rightAction={
              <button
                type="button"
                className="btn btn-primary"
                onClick={handleUpload}
                disabled={uploading}
              >
                <FileSpreadsheet size={16} />
                <span>{uploading ? 'Uploading...' : 'Validate & Upload CSV'}</span>
              </button>
            }
          >
            <div className="grid-3">
              {TARGET_FIELDS.map((field) => (
                <div key={field.key} className="form-group">
                  <label className="form-label">{field.label}</label>
                  <select
                    className="form-select"
                    value={mapping[field.key] || ''}
                    onChange={(e) => setMapping({ ...mapping, [field.key]: e.target.value })}
                  >
                    <option value="">-- Not mapped --</option>
                    {headers.map((h) => (
                      <option key={h} value={h}>
                        {h}
                      </option>
                    ))}
                  </select>
                </div>
              ))}
            </div>
          </ChartCard>

          <ChartCard
            title="3. CSV Preview (First 6 Rows)"
            subtitle="Verify text, dates, and sources look accurate before uploading"
          >
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    {headers.map((h) => (
                      <th key={h}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {previewRows.map((row, idx) => (
                    <tr key={idx}>
                      {headers.map((h) => (
                        <td key={h} style={{ maxWidth: 300 }}>
                          {row[h] || <span style={{ color: 'var(--color-text-muted)' }}>—</span>}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </ChartCard>
        </>
      ) : null}
    </div>
  );
}
