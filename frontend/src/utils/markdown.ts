/**
 * Lightweight, zero-dependency, XSS-safe Markdown renderer + .md export + A4 print utility.
 * Supports headings, paragraphs, bold/italic/strike, inline code, fenced code blocks,
 * blockquotes, ordered/unordered lists, GFM pipe tables, horizontal rules, and safe links.
 */

export function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function sanitizeUrl(url: string): string {
  const trimmed = url.trim()
  if (/^(https?:\/\/|mailto:|\/|#)/i.test(trimmed)) {
    return trimmed.replace(/"/g, '&quot;')
  }
  return '#'
}

function renderInline(text: string): string {
  // Extract inline code segments first so formatting rules don't run inside them
  const codePlaceholders: string[] = []
  let out = escapeHtml(text).replace(/`([^`\n]+)`/g, (_m, code: string) => {
    const idx = codePlaceholders.length
    codePlaceholders.push(`<code class="md-inline-code">${code}</code>`)
    return `\u0000CODE_${idx}\u0000`
  })

  // Safe links: [label](url)
  out = out.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_m, label: string, url: string) => {
    const safeHref = sanitizeUrl(url)
    const external = /^https?:\/\//i.test(safeHref) ? ' target="_blank" rel="noopener noreferrer"' : ''
    return `<a href="${safeHref}"${external}>${label}</a>`
  })

  // Bold + Italic ***text***
  out = out.replace(/\*\*\*([^*]+)\*\*\*/g, '<strong><em>$1</em></strong>')
  // Bold **text** or __text__
  out = out.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
  out = out.replace(/__([^_]+)__/g, '<strong>$1</strong>')
  // Italic *text*
  out = out.replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>')
  // Strikethrough ~~text~~
  out = out.replace(/~~([^~]+)~~/g, '<del>$1</del>')

  // Restore inline code
  out = out.replace(/\u0000CODE_(\d+)\u0000/g, (_m, idxStr: string) => {
    return codePlaceholders[Number(idxStr)] || ''
  })

  return out
}

function isTableSeparator(line: string): boolean {
  const trimmed = line.trim()
  if (!trimmed.includes('|') || !trimmed.includes('-')) return false
  const stripped = trimmed.replace(/^\|/, '').replace(/\|$/, '')
  const cells = stripped.split('|')
  return cells.length >= 1 && cells.every((c) => /^\s*:?-{3,}:?\s*$/.test(c))
}

function splitTableRow(line: string): string[] {
  const stripped = line.trim().replace(/^\|/, '').replace(/\|$/, '')
  return stripped.split('|').map((cell) => cell.trim())
}

export function renderMarkdown(source?: string | null): string {
  if (!source) return ''
  const lines = source.replace(/\r\n/g, '\n').replace(/\r/g, '\n').split('\n')
  const html: string[] = []
  let i = 0

  while (i < lines.length) {
    const line = lines[i]
    const trimmed = line.trim()

    // Blank line
    if (!trimmed) {
      i += 1
      continue
    }

    // Fenced code block ```lang
    const fenceMatch = trimmed.match(/^```([\w+-]*)\s*$/)
    if (fenceMatch) {
      const lang = escapeHtml(fenceMatch[1] || '')
      const codeLines: string[] = []
      i += 1
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        codeLines.push(lines[i])
        i += 1
      }
      if (i < lines.length && lines[i].trim().startsWith('```')) {
        i += 1
      }
      const langBadge = lang ? `<div class="md-code-lang">${lang}</div>` : ''
      html.push(
        `<div class="md-code-block">${langBadge}<pre><code>${escapeHtml(codeLines.join('\n'))}</code></pre></div>`
      )
      continue
    }

    // Horizontal rule
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
      html.push('<hr class="md-hr" />')
      i += 1
      continue
    }

    // Headings # to ######
    const headingMatch = trimmed.match(/^(#{1,6})\s+(.+)$/)
    if (headingMatch) {
      const level = headingMatch[1].length
      html.push(`<h${level}>${renderInline(headingMatch[2])}</h${level}>`)
      i += 1
      continue
    }

    // Blockquote
    if (trimmed.startsWith('>')) {
      const quoteLines: string[] = []
      while (i < lines.length && lines[i].trim().startsWith('>')) {
        quoteLines.push(lines[i].trim().replace(/^>\s?/, ''))
        i += 1
      }
      html.push(`<blockquote>${renderMarkdown(quoteLines.join('\n'))}</blockquote>`)
      continue
    }

    // GFM Pipe Table
    if (trimmed.includes('|') && i + 1 < lines.length && isTableSeparator(lines[i + 1])) {
      const headerCells = splitTableRow(line)
      i += 2
      const bodyRows: string[][] = []
      while (i < lines.length && lines[i].trim() && lines[i].includes('|')) {
        bodyRows.push(splitTableRow(lines[i]))
        i += 1
      }
      const thead = `<thead><tr>${headerCells.map((c) => `<th>${renderInline(c)}</th>`).join('')}</tr></thead>`
      const tbody = bodyRows.length
        ? `<tbody>${bodyRows
            .map(
              (r) =>
                `<tr>${headerCells
                  .map((_h, idx) => `<td>${renderInline(r[idx] ?? '')}</td>`)
                  .join('')}</tr>`
            )
            .join('')}</tbody>`
        : ''
      html.push(`<div class="md-table-wrap"><table>${thead}${tbody}</table></div>`)
      continue
    }

    // Unordered list
    if (/^[-*+]\s+/.test(trimmed)) {
      const items: string[] = []
      while (i < lines.length && /^[-*+]\s+/.test(lines[i].trim())) {
        items.push(`<li>${renderInline(lines[i].trim().replace(/^[-*+]\s+/, ''))}</li>`)
        i += 1
      }
      html.push(`<ul>${items.join('')}</ul>`)
      continue
    }

    // Ordered list
    if (/^\d+\.\s+/.test(trimmed)) {
      const items: string[] = []
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(`<li>${renderInline(lines[i].trim().replace(/^\d+\.\s+/, ''))}</li>`)
        i += 1
      }
      html.push(`<ol>${items.join('')}</ol>`)
      continue
    }

    // Paragraph (collect consecutive non-block lines)
    const paraLines: string[] = []
    while (i < lines.length) {
      const cur = lines[i]
      const curTrim = cur.trim()
      if (
        !curTrim ||
        curTrim.startsWith('```') ||
        /^#{1,6}\s+/.test(curTrim) ||
        curTrim.startsWith('>') ||
        /^(-{3,}|\*{3,}|_{3,})$/.test(curTrim) ||
        /^[-*+]\s+/.test(curTrim) ||
        /^\d+\.\s+/.test(curTrim) ||
        (curTrim.includes('|') && i + 1 < lines.length && isTableSeparator(lines[i + 1]))
      ) {
        break
      }
      paraLines.push(renderInline(cur))
      i += 1
    }
    html.push(`<p>${paraLines.join('<br />')}</p>`)
  }

  return html.join('\n')
}

export function downloadMarkdownFile(filename: string, contentMd: string): void {
  const safeName = filename.replace(/[\\/:*?"<>|]/g, '_').trim() || 'study_note'
  const finalName = safeName.toLowerCase().endsWith('.md') ? safeName : `${safeName}.md`
  const blob = new Blob([contentMd || ''], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = finalName
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

export function printMarkdownA4(
  title: string,
  contentMd: string,
  meta?: { courseTitle?: string; chapterTitle?: string; updatedAt?: string; sourceLabel?: string }
): void {
  const renderedBody = renderMarkdown(contentMd)
  const metaParts: string[] = []
  if (meta?.courseTitle) metaParts.push(`课程：${escapeHtml(meta.courseTitle)}`)
  if (meta?.chapterTitle) metaParts.push(`章节：${escapeHtml(meta.chapterTitle)}`)
  if (meta?.sourceLabel) metaParts.push(`来源：${escapeHtml(meta.sourceLabel)}`)
  if (meta?.updatedAt) metaParts.push(`更新时间：${escapeHtml(meta.updatedAt)}`)

  const docHtml = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <title>${escapeHtml(title)}</title>
  <style>
    @page {
      size: A4;
      margin: 18mm 16mm;
    }
    * { box-sizing: border-box; }
    body {
      font-family: "PingFang SC", "Microsoft YaHei", "Segoe UI", Arial, sans-serif;
      color: #1a2433;
      line-height: 1.75;
      font-size: 13.5px;
      margin: 0;
      padding: 0;
    }
    .print-header {
      border-bottom: 2px solid #1b365d;
      padding-bottom: 10px;
      margin-bottom: 18px;
    }
    .print-title {
      font-size: 21px;
      font-weight: 700;
      color: #1b365d;
      margin: 0 0 6px;
    }
    .print-meta {
      font-size: 12px;
      color: #5b6b82;
      display: flex;
      flex-wrap: wrap;
      gap: 14px;
    }
    h1, h2, h3, h4 { color: #1b365d; margin: 16px 0 8px; page-break-after: avoid; }
    h1 { font-size: 18px; border-bottom: 1px solid #d9e2ec; padding-bottom: 4px; }
    h2 { font-size: 16px; }
    h3 { font-size: 14.5px; }
    p { margin: 8px 0; }
    ul, ol { margin: 8px 0; padding-left: 22px; }
    li { margin: 4px 0; }
    blockquote {
      margin: 10px 0;
      padding: 8px 14px;
      border-left: 3px solid #1b365d;
      background: #f3f7fc;
      color: #334155;
    }
    .md-inline-code {
      background: #eef2f7;
      padding: 1px 5px;
      border-radius: 4px;
      font-family: Consolas, Menlo, monospace;
      font-size: 12.5px;
    }
    .md-code-block {
      margin: 10px 0;
      border: 1px solid #dce3ee;
      border-radius: 6px;
      overflow: hidden;
      page-break-inside: avoid;
    }
    .md-code-lang {
      background: #eaf0f8;
      color: #1b365d;
      font-size: 11px;
      font-weight: 600;
      padding: 3px 10px;
    }
    .md-code-block pre {
      margin: 0;
      padding: 10px 12px;
      background: #f8fafc;
      font-family: Consolas, Menlo, monospace;
      font-size: 12px;
      white-space: pre-wrap;
      word-break: break-word;
    }
    .md-table-wrap { margin: 10px 0; page-break-inside: avoid; }
    table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
    th, td { border: 1px solid #cbd5e1; padding: 6px 10px; text-align: left; }
    th { background: #eaf0f8; color: #1b365d; font-weight: 600; }
    hr { border: none; border-top: 1px solid #dce3ee; margin: 14px 0; }
  </style>
</head>
<body>
  <div class="print-header">
    <h1 class="print-title">${escapeHtml(title)}</h1>
    ${metaParts.length ? `<div class="print-meta">${metaParts.map((m) => `<span>${m}</span>`).join('')}</div>` : ''}
  </div>
  <article class="md-body">${renderedBody}</article>
</body>
</html>`

  const iframe = document.createElement('iframe')
  iframe.style.position = 'fixed'
  iframe.style.right = '0'
  iframe.style.bottom = '0'
  iframe.style.width = '0'
  iframe.style.height = '0'
  iframe.style.border = '0'
  document.body.appendChild(iframe)

  const win = iframe.contentWindow
  const doc = iframe.contentDocument || win?.document
  if (!win || !doc) {
    document.body.removeChild(iframe)
    return
  }

  doc.open()
  doc.write(docHtml)
  doc.close()

  setTimeout(() => {
    try {
      win.focus()
      win.print()
    } finally {
      setTimeout(() => {
        if (iframe.parentNode) {
          iframe.parentNode.removeChild(iframe)
        }
      }, 1000)
    }
  }, 150)
}
