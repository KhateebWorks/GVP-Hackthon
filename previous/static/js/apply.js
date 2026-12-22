/* Interactive SevaSetu AI Application Workspace */
(function () {
  const ctx = window.SS_APP_CTX;
  const service = ctx.service;
  const lang = ctx.lang || 'en';
  let appId = ctx.applicationId;
  let appState = null;
  let pendingOrder = null;

  function fieldLabel(f) {
    return f[`label_${lang}`] || f.label_en || f.name;
  }

  function renderForm(formData = {}) {
    const formEl = document.getElementById('dynamic-app-form');
    if (!formEl) return;
    formEl.innerHTML = service.fields_schema.map(f => {
      const val = formData[f.name] !== undefined && formData[f.name] !== null ? formData[f.name] : '';
      const req = f.required ? '<span class="ss-req">*</span>' : '';
      const dis = ctx.readOnly ? 'disabled' : '';
      const fullSpan = f.type === 'textarea' ? 'style="grid-column:1 / -1;"' : '';
      let inputHtml = '';
      if (f.type === 'textarea') {
        inputHtml = `<textarea class="ss-textarea" rows="2" data-field="${f.name}" id="fld-${f.name}" placeholder="${SevaSetu.escapeHtml(f.placeholder || '')}" ${dis}>${SevaSetu.escapeHtml(val)}</textarea>`;
      } else if (f.type === 'select') {
        const opts = (f.options || []).map(o => `<option value="${SevaSetu.escapeHtml(o)}" ${val === o ? 'selected' : ''}>${SevaSetu.escapeHtml(o)}</option>`).join('');
        inputHtml = `<select class="ss-select" data-field="${f.name}" id="fld-${f.name}" ${dis}><option value="">-- Select --</option>${opts}</select>`;
      } else {
        inputHtml = `<input class="ss-input" type="${f.type === 'number' ? 'text' : (f.type || 'text')}" data-field="${f.name}" id="fld-${f.name}" value="${SevaSetu.escapeHtml(val)}" placeholder="${SevaSetu.escapeHtml(f.placeholder || '')}" ${dis}>`;
      }
      return `<div class="ss-field" ${fullSpan}><label class="ss-label" for="fld-${f.name}">${SevaSetu.escapeHtml(fieldLabel(f))}${req}</label>${inputHtml}<div class="ss-help" id="help-${f.name}"></div></div>`;
    }).join('');
  }

  function collectFormData() {
    const data = {};
    document.querySelectorAll('#dynamic-app-form [data-field]').forEach(el => {
      data[el.dataset.field] = el.value.trim();
    });
    return data;
  }

  async function ensureDraftExists() {
    const formData = collectFormData();
    if (!appId) {
      const res = await SevaSetu.api('/api/applications', {
        method: 'POST',
        body: { service_id: service.id, form_data: formData },
      });
      appId = res.application.id;
      appState = res.application;
      window.history.replaceState({}, '', `/applications/${appId}`);
      SevaSetu.toast(`Draft created: ${appState.reference_no}`, 'success');
    } else {
      const res = await SevaSetu.api(`/api/applications/${appId}`, {
        method: 'PUT',
        body: { form_data: formData },
      });
      appState = res.application;
    }
    renderAll();
    return appState;
  }

  window.ssSaveBeforeLanguageSwitch = async function () {
    if (!ctx.readOnly && appId) {
      try { await SevaSetu.api(`/api/applications/${appId}`, { method: 'PUT', body: { form_data: collectFormData() } }); } catch (_) {}
    }
  };

  function highlightFormIssues(issues) {
    document.querySelectorAll('#dynamic-app-form .ss-input, #dynamic-app-form .ss-textarea, #dynamic-app-form .ss-select').forEach(el => {
      el.classList.remove('has-error', 'has-warning');
    });
    document.querySelectorAll('#dynamic-app-form .ss-help').forEach(el => { el.textContent = ''; });
    (issues || []).forEach(iss => {
      const el = document.getElementById(`fld-${iss.field_name}`);
      const help = document.getElementById(`help-${iss.field_name}`);
      if (el) el.classList.add((iss.severity === 'critical' || iss.severity === 'error') ? 'has-error' : 'has-warning');
      if (help && !help.textContent) help.textContent = iss.explanation;
    });
  }

  function renderDocs(docs) {
    const el = document.getElementById('docs-list');
    if (!el) return;
    if (!docs || !docs.length) {
      el.innerHTML = '<p class="ss-muted ss-small">No documents uploaded yet. Upload PDF, JPG, JPEG, or PNG files above.</p>';
      return;
    }
    el.innerHTML = docs.map(d => {
      const ef = d.extracted_fields || {};
      const fieldRows = Object.keys(ef).length
        ? Object.entries(ef).map(([k, v]) => `
            <div class="ss-field" style="margin-bottom:8px;">
              <label class="ss-label ss-small">${SevaSetu.escapeHtml(k.replace(/_/g, ' '))}</label>
              <input class="ss-input" data-ocr-doc="${d.id}" data-ocr-key="${SevaSetu.escapeHtml(k)}" value="${SevaSetu.escapeHtml((d.confirmed_fields && d.confirmed_fields[k]) || v)}" ${ctx.readOnly ? 'disabled' : ''}>
            </div>
          `).join('')
        : `<p class="ss-small ss-muted">No structured fields automatically detected (engine: ${SevaSetu.escapeHtml(d.ocr_engine)}). Check readability or enter fields manually.</p>`;

      const preview = d.mime_type.includes('pdf')
        ? `<iframe class="ss-doc-preview" src="${d.preview_url}" title="${SevaSetu.escapeHtml(d.original_filename)}"></iframe>`
        : `<img class="ss-doc-preview" style="object-fit:contain;" src="${d.preview_url}" alt="${SevaSetu.escapeHtml(d.original_filename)}">`;

      return `
        <div class="ss-card-muted ss-mb-3">
          <div class="ss-between ss-mb-2">
            <div>
              <strong>${SevaSetu.escapeHtml(d.original_filename)}</strong>
              <span class="ss-badge ss-badge-sage" style="margin-left:6px;">${SevaSetu.escapeHtml(d.doc_type)}</span>
              <span class="ss-badge ss-badge-info" style="margin-left:4px;">Class: ${SevaSetu.escapeHtml(d.detected_doc_class)}</span>
              ${d.applicant_confirmed_ocr ? '<span class="ss-badge ss-badge-success" style="margin-left:4px;">OCR Confirmed</span>' : ''}
              ${d.is_expired ? '<span class="ss-badge ss-badge-error" style="margin-left:4px;">Expired</span>' : ''}
              ${d.is_duplicate ? '<span class="ss-badge ss-badge-warning" style="margin-left:4px;">Duplicate SHA-256</span>' : ''}
              ${!d.is_readable ? '<span class="ss-badge ss-badge-warning" style="margin-left:4px;">Low Readability</span>' : ''}
            </div>
            <div class="ss-flex" style="gap:8px;">
              <span class="ss-small ss-muted">Readability: <strong>${d.readability_score}%</strong> • Engine: ${SevaSetu.escapeHtml(d.ocr_engine)}</span>
              ${ctx.readOnly ? '' : `<button type="button" class="ss-btn ss-btn-danger ss-btn-sm" onclick="window.ssDeleteDoc(${d.id})">Delete</button>`}
            </div>
          </div>
          <div class="ss-split">
            <div>${preview}</div>
            <div>
              <div class="ss-small" style="font-weight:700; margin-bottom:8px;">Extracted Fields (Edit &amp; Confirm)</div>
              ${fieldRows}
              ${Object.keys(ef).length && !ctx.readOnly ? `
                <div class="ss-flex ss-mt-2" style="flex-wrap:wrap;">
                  <button type="button" class="ss-btn ss-btn-secondary ss-btn-sm" onclick="window.ssConfirmOcr(${d.id}, false)">Confirm OCR</button>
                  <button type="button" class="ss-btn ss-btn-primary ss-btn-sm" onclick="window.ssConfirmOcr(${d.id}, true)">Confirm &amp; Smart-Fill Form</button>
                </div>` : ''}
              <details class="ss-mt-2">
                <summary class="ss-small ss-muted" style="cursor:pointer;">Raw extracted OCR text</summary>
                <pre class="ss-mono" style="white-space:pre-wrap; background:var(--ss-surface); padding:10px; border-radius:8px; max-height:140px; overflow:auto; border:1px solid var(--ss-border);">${SevaSetu.escapeHtml(d.extracted_text || '(empty)')}</pre>
              </details>
            </div>
          </div>
        </div>
      `;
    }).join('');
  }

  window.ssConfirmOcr = async function (docId, applyToForm) {
    const fields = {};
    document.querySelectorAll(`[data-ocr-doc="${docId}"]`).forEach(inp => {
      fields[inp.dataset.ocrKey] = inp.value.trim();
    });
    try {
      const res = await SevaSetu.api(`/api/applications/${appId}/documents/${docId}/confirm-ocr`, {
        method: 'POST',
        body: { confirmed_fields: fields, apply_to_form: applyToForm },
      });
      if (res.application) {
        appState = res.application;
        renderAll();
      } else {
        await loadApplication();
      }
      SevaSetu.toast(applyToForm ? 'OCR confirmed, form updated & revalidated!' : 'OCR extraction confirmed & revalidated!', 'success');
    } catch (e) {
      SevaSetu.toast(e.message, 'error');
    }
  };

  window.ssDeleteDoc = async function (docId) {
    try {
      await SevaSetu.api(`/api/applications/${appId}/documents/${docId}`, { method: 'DELETE' });
      SevaSetu.toast('Document removed.', 'info');
      await loadApplication();
    } catch (e) {
      SevaSetu.toast(e.message, 'error');
    }
  };

  function renderValidation(a) {
    const latest = a.latest_run;
    const init = a.initial_run;
    const comp = document.getElementById('comparison-banner');
    const container = document.getElementById('issues-container');
    if (latest && comp) {
      comp.classList.remove('ss-hidden');
      comp.innerHTML = `
        <div class="ss-kpi"><div class="ss-kpi-label">Initial Issues (Run #1)</div><div class="ss-kpi-value">${init ? init.total_issues : latest.total_issues}</div></div>
        <div class="ss-kpi"><div class="ss-kpi-label">Resolved Since Initial</div><div class="ss-kpi-value" style="color:var(--ss-success);">${latest.resolved_since_initial}</div></div>
        <div class="ss-kpi"><div class="ss-kpi-label">Remaining Issues</div><div class="ss-kpi-value" style="color:var(--ss-terracotta);">${latest.total_issues}</div></div>
        <div class="ss-kpi"><div class="ss-kpi-label">Validation Run</div><div class="ss-kpi-value">#${latest.run_number}</div></div>
      `;
    }
    if (!latest || !latest.issues || !latest.issues.length) {
      container.innerHTML = latest
        ? '<div class="ss-alert ss-alert-success">No open validation issues detected! Proceed to review and acknowledge readiness before submitting.</div>'
        : '<p class="ss-muted ss-small">Click <strong>Run AI Validation</strong> to analyze your application.</p>';
      highlightFormIssues([]);
      return;
    }
    highlightFormIssues(latest.issues);
    container.innerHTML = latest.issues.map(iss => {
      const resolved = iss.resolution_status !== 'open';
      return `
        <div class="ss-issue-card sev-${iss.severity} ${resolved ? 'resolved' : ''}">
          <div class="ss-between">
            <div class="ss-flex" style="gap:8px; flex-wrap:wrap;">
              ${SevaSetu.severityBadge(iss.severity)}
              <strong>${SevaSetu.escapeHtml(iss.field_name)}</strong>
              <span class="ss-badge ss-badge-sage">${SevaSetu.escapeHtml(SevaSetu.certaintyLabel(iss.certainty_label))}</span>
              <span class="ss-mono ss-muted">${SevaSetu.escapeHtml(iss.rule_code)}</span>
              ${iss.confidence !== null ? `<span class="ss-small ss-muted">Conf: ${Math.round(iss.confidence * 100)}%</span>` : ''}
            </div>
            ${resolved ? `<span class="ss-badge ss-badge-success">${SevaSetu.escapeHtml(iss.resolution_status.toUpperCase())}</span>` : ''}
          </div>
          <div class="ss-mt-1" style="font-size:14px;">${SevaSetu.escapeHtml(iss.explanation)}</div>
          <div class="ss-small ss-muted ss-mt-1">
            Entered: <span class="ss-mono">${SevaSetu.escapeHtml(iss.entered_value || '(empty)')}</span>
            ${iss.extracted_value !== null ? ` &nbsp;|&nbsp; Extracted / Reference: <span class="ss-mono">${SevaSetu.escapeHtml(iss.extracted_value)}</span>` : ''}
            &nbsp;|&nbsp; Method: ${SevaSetu.escapeHtml(iss.detection_method)}
          </div>
          <div class="ss-small ss-mt-1"><strong>Suggested correction:</strong> ${SevaSetu.escapeHtml(iss.suggestion || '—')}</div>
          ${ctx.readOnly || resolved ? '' : `
            <div class="ss-mt-2 ss-flex" style="flex-wrap:wrap; align-items:center;">
              <input class="ss-input" style="max-width:240px; padding:6px 10px;" id="edit-${iss.id}" value="${SevaSetu.escapeHtml(iss.suggestion_en || iss.entered_value || '')}" placeholder="Manual value">
              <button type="button" class="ss-btn ss-btn-primary ss-btn-sm" onclick="window.ssPromptIssueConfirm(${iss.id}, 'accepted')">Accept Suggestion</button>
              <button type="button" class="ss-btn ss-btn-secondary ss-btn-sm" onclick="window.ssPromptIssueConfirm(${iss.id}, 'edited')">Save Edited Value</button>
              <button type="button" class="ss-btn ss-btn-outline ss-btn-sm" onclick="window.ssPromptIssueConfirm(${iss.id}, 'rejected')">Keep Original</button>
            </div>
            <div id="confirm-bar-${iss.id}" class="ss-alert ss-alert-sage ss-small ss-hidden ss-mt-2" style="margin-bottom:0;">
              <div class="ss-between">
                <span id="confirm-text-${iss.id}"></span>
                <div class="ss-flex" style="gap:8px;">
                  <button type="button" class="ss-btn ss-btn-primary ss-btn-sm" id="confirm-yes-${iss.id}">Confirm &amp; Revalidate</button>
                  <button type="button" class="ss-btn ss-btn-outline ss-btn-sm" onclick="document.getElementById('confirm-bar-${iss.id}').classList.add('ss-hidden')">Cancel</button>
                </div>
              </div>
            </div>
          `}
        </div>
      `;
    }).join('');
  }

  window.ssPromptIssueConfirm = function (issueId, action) {
    const val = document.getElementById(`edit-${issueId}`)?.value?.trim() || '';
    if (action === 'edited' && !val) {
      SevaSetu.toast('Please enter a value before saving.', 'error');
      return;
    }
    const bar = document.getElementById(`confirm-bar-${issueId}`);
    const txt = document.getElementById(`confirm-text-${issueId}`);
    const yes = document.getElementById(`confirm-yes-${issueId}`);
    if (!bar || !txt || !yes) return;
    if (action === 'accepted') {
      txt.innerHTML = 'Explicit Confirmation: Apply the suggested correction and record it in the audit trail?';
    } else if (action === 'edited') {
      txt.innerHTML = `Explicit Confirmation: Update field to <strong>${SevaSetu.escapeHtml(val)}</strong> and record in the audit trail?`;
    } else {
      txt.innerHTML = 'Explicit Confirmation: Keep your original value and acknowledge this warning?';
    }
    yes.onclick = () => window.ssRespondIssue(issueId, action);
    bar.classList.remove('ss-hidden');
  };

  window.ssRespondIssue = async function (issueId, action) {
    const val = document.getElementById(`edit-${issueId}`)?.value?.trim() || '';
    try {
      const res = await SevaSetu.api(`/api/applications/${appId}/issues/${issueId}/respond`, {
        method: 'POST',
        body: { action, explicit_confirmation: true, value: val },
      });
      if (res.application) {
        appState = res.application;
        renderAll();
      } else {
        await loadApplication();
      }
      SevaSetu.toast(`Correction confirmed (${action}) & revalidated!`, 'success');
    } catch (e) {
      SevaSetu.toast(e.message, 'error');
    }
  };

  function renderBanking(a) {
    if (!service.requires_banking) return;
    const b = a.banking;
    const banner = document.getElementById('banking-status-banner');
    if (b) {
      document.getElementById('b-holder').value = b.account_holder_name || '';
      document.getElementById('b-ifsc').value = b.ifsc_code || '';
      document.getElementById('b-bank').value = b.bank_name || '';
      document.getElementById('b-branch').value = b.branch_name || '';
      document.getElementById('b-type').value = b.account_type || 'Savings';
      document.getElementById('b-consent').checked = !!b.consent_given;
      document.getElementById('b-masked-note').textContent = b.account_number_masked ? `Saved (encrypted): ${b.account_number_masked}` : '';
      const simTag = b.is_simulated_mode ? '<span class="ss-badge ss-badge-warning">SIMULATED MODE (No External Credentials)</span>' : '<span class="ss-badge ss-badge-success">Authorised Sandbox Provider</span>';
      banner.innerHTML = `
        <div class="ss-card-muted">
          <div class="ss-between">
            <div><strong>Verification Status:</strong> ${SevaSetu.escapeHtml(b.verification_status)} &nbsp; ${simTag}</div>
            <span class="ss-small ss-muted">Format Check: <strong>${SevaSetu.escapeHtml(b.basic_format_status)}</strong> • Name Match: ${b.name_match_score !== null ? Math.round(b.name_match_score * 100) + '%' : '—'}</span>
          </div>
          ${b.verification_reference_id ? `<div class="ss-small ss-mono ss-muted ss-mt-1">Ref: ${SevaSetu.escapeHtml(b.verification_reference_id)} • Provider: ${SevaSetu.escapeHtml(b.provider_name)}</div>` : ''}
        </div>
      `;
    } else {
      banner.innerHTML = '<div class="ss-alert ss-alert-sage ss-small">Banking details not saved yet.</div>';
    }
    const logsEl = document.getElementById('banking-logs');
    if (logsEl && a.banking_logs && a.banking_logs.length) {
      logsEl.innerHTML = `<h4 class="ss-mb-1">Verification Request History</h4>` + a.banking_logs.map(l => `
        <div class="ss-small" style="padding:8px 0; border-bottom:1px solid var(--ss-border);">
          <span class="ss-mono">${SevaSetu.escapeHtml(l.reference_id)}</span> • <strong>${SevaSetu.escapeHtml(l.status)}</strong> (${SevaSetu.escapeHtml(l.mode)}) — ${SevaSetu.formatDate(l.created_at)}
          ${l.error_message ? `<div style="color:var(--ss-error);">${SevaSetu.escapeHtml(l.error_message)}</div>` : ''}
        </div>
      `).join('');
    }
  }

  function renderPayments(a) {
    if (!service.has_application_fee) return;
    const modeNote = document.getElementById('payment-mode-note');
    if (modeNote) {
      modeNote.textContent = a.razorpay_configured
        ? 'Live Razorpay Test Mode credentials detected (HMAC server-side verification active).'
        : 'Razorpay credentials not configured — clearly labelled simulated test checkout enabled.';
    }
    const histEl = document.getElementById('payments-history');
    if (!a.payments || !a.payments.length) {
      histEl.innerHTML = '<p class="ss-muted ss-small">No payment transactions recorded for this application.</p>';
      return;
    }
    histEl.innerHTML = `
      <div class="ss-table-wrap"><table class="ss-table">
        <thead><tr><th>Receipt</th><th>Order ID</th><th>Amount</th><th>Status</th><th>Mode</th><th>Date</th></tr></thead>
        <tbody>${a.payments.map(p => `
          <tr>
            <td class="ss-mono">${SevaSetu.escapeHtml(p.receipt_no)}</td>
            <td class="ss-mono">${SevaSetu.escapeHtml(p.razorpay_order_id)}</td>
            <td>₹${p.amount_inr.toFixed(2)}</td>
            <td>${SevaSetu.statusBadge(p.status)}</td>
            <td>${p.is_simulated ? '<span class="ss-badge ss-badge-warning">Simulated</span>' : '<span class="ss-badge ss-badge-success">Razorpay Test</span>'}</td>
            <td>${SevaSetu.formatDate(p.created_at)}</td>
          </tr>`).join('')}
        </tbody>
      </table></div>
    `;
  }

  function renderAll() {
    if (!appState) return;
    document.getElementById('app-ref-badge').textContent = appState.reference_no;
    document.getElementById('app-status-badge').innerHTML = SevaSetu.statusBadge(appState.status);
    const pdfBtn = document.getElementById('btn-pdf-report');
    pdfBtn.href = `/api/applications/${appId}/report.pdf`;
    pdfBtn.classList.remove('ss-hidden');
    document.getElementById('submit-pdf-link').href = `/api/applications/${appId}/report.pdf`;

    const score = appState.readiness_score || 0;
    document.getElementById('readiness-value').textContent = score;
    const bar = document.getElementById('readiness-bar');
    bar.style.width = `${score}%`;
    bar.className = `ss-meter-fill ${score < 55 ? 'low' : (score < 80 ? 'warn' : '')}`;
    document.getElementById('issues-summary-text').textContent = `${appState.latest_issue_count || 0} open issues • Run #${appState.latest_run ? appState.latest_run.run_number : 0}`;

    renderForm(appState.form_data || {});
    renderDocs(appState.documents || []);
    renderValidation(appState);
    renderBanking(appState);
    renderPayments(appState);

    // Corrections history
    const corrEl = document.getElementById('corrections-history');
    if (corrEl) {
      corrEl.innerHTML = (appState.corrections && appState.corrections.length)
        ? appState.corrections.map(c => `
            <div style="padding:8px 0; border-bottom:1px solid var(--ss-border);">
              <strong>${SevaSetu.escapeHtml(c.field_name)}</strong> (${SevaSetu.escapeHtml(c.action)}) —
              <span class="ss-mono">${SevaSetu.escapeHtml(c.original_value || '(empty)')}</span> →
              <span class="ss-mono" style="color:var(--ss-success);">${SevaSetu.escapeHtml(c.confirmed_value || '')}</span>
              <span class="ss-muted"> • ${SevaSetu.formatDate(c.created_at)}</span>
            </div>
          `).join('')
        : 'No applicant-confirmed corrections recorded yet.';
    }

    // Breakdown cards
    const bd = appState.readiness_breakdown || {};
    const bdEl = document.getElementById('readiness-breakdown-grid');
    if (bdEl) {
      bdEl.innerHTML = Object.entries({
        'Completeness': bd.completeness || 0,
        'Document Availability': bd.document_availability || 0,
        'Document Readability': bd.document_readability || 0,
        'Information Consistency': bd.information_consistency || 0,
        'Required Validations': bd.required_validations || 0,
        'Overall Readiness': score,
      }).map(([label, val]) => `
        <div class="ss-kpi"><div class="ss-kpi-label">${label}</div><div class="ss-kpi-value" style="font-size:24px;">${val}%</div></div>
      `).join('');
    }

    // Officer remarks
    const remBox = document.getElementById('officer-remarks-box');
    if (remBox && appState.officer_remarks) {
      remBox.classList.remove('ss-hidden');
      remBox.innerHTML = `<strong>Government Officer Remarks:</strong> ${SevaSetu.escapeHtml(appState.officer_remarks)}`;
    }

    // Audit trail
    const audEl = document.getElementById('app-audit-list');
    if (audEl) {
      audEl.innerHTML = (appState.audit_trail || []).slice(0, 20).map(x => `
        <div style="padding:7px 0; border-bottom:1px solid var(--ss-border);">
          <strong>${SevaSetu.escapeHtml(x.action.replace(/_/g, ' '))}</strong>
          <span class="ss-badge ss-badge-sage" style="margin-left:6px; font-size:10px;">${SevaSetu.escapeHtml(x.user_role)}</span>
          <span class="ss-muted"> • ${SevaSetu.formatDate(x.timestamp)}</span>
        </div>
      `).join('') || 'No audit entries yet.';
    }
  }

  async function loadApplication() {
    if (!appId) {
      renderForm({});
      return;
    }
    const res = await SevaSetu.api(`/api/applications/${appId}`);
    appState = res.application;
    renderAll();
  }

  function switchTab(name) {
    document.querySelectorAll('.ss-step-tab').forEach(b => b.classList.toggle('active', b.dataset.tab === name));
    ['form', 'docs', 'validate', 'banking', 'payment', 'submit'].forEach(t => {
      const sec = document.getElementById(`tab-${t}`);
      if (sec) sec.classList.toggle('ss-hidden', t !== name);
    });
  }

  document.querySelectorAll('.ss-step-tab').forEach(btn => {
    btn.addEventListener('click', () => switchTab(btn.dataset.tab));
  });

  document.getElementById('btn-save-draft')?.addEventListener('click', async () => {
    try { await ensureDraftExists(); SevaSetu.toast('Draft saved.', 'success'); } catch (e) { SevaSetu.toast(e.message, 'error'); }
  });

  document.getElementById('btn-save-continue')?.addEventListener('click', async () => {
    try { await ensureDraftExists(); switchTab('docs'); } catch (e) { SevaSetu.toast(e.message, 'error'); }
  });

  async function triggerValidation() {
    try {
      await ensureDraftExists();
      const res = await SevaSetu.api(`/api/applications/${appId}/validate`, { method: 'POST' });
      appState = res.application;
      renderAll();
      switchTab('validate');
      SevaSetu.toast(`Validation Run #${res.run.run_number} complete — ${res.run.total_issues} issue(s) flagged.`, 'info');
    } catch (e) {
      SevaSetu.toast(e.message, 'error');
    }
  }
  document.getElementById('btn-run-validation')?.addEventListener('click', triggerValidation);
  document.getElementById('btn-revalidate')?.addEventListener('click', triggerValidation);

  document.getElementById('doc-upload-form')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      await ensureDraftExists();
      const fileInp = document.getElementById('doc-file-input');
      if (!fileInp.files.length) return;
      const fd = new FormData();
      fd.append('doc_type', document.getElementById('doc-type-select').value);
      fd.append('file', fileInp.files[0]);
      const res = await SevaSetu.api(`/api/applications/${appId}/documents`, { method: 'POST', body: fd });
      fileInp.value = '';
      SevaSetu.toast(`Uploaded & extracted via ${res.document.ocr_engine}`, 'success');
      await loadApplication();
    } catch (err) {
      SevaSetu.toast(err.message, 'error');
    }
  });

  // Banking handlers
  document.getElementById('btn-ifsc-lookup')?.addEventListener('click', async () => {
    const code = document.getElementById('b-ifsc').value.trim().toUpperCase();
    if (!code) return;
    try {
      const res = await SevaSetu.api(`/api/ifsc/${encodeURIComponent(code)}`);
      if (res.found) {
        document.getElementById('b-bank').value = res.reference.bank_name;
        document.getElementById('b-branch').value = res.reference.branch_name;
        document.getElementById('ifsc-lookup-note').textContent = `Matched: ${res.reference.bank_name}, ${res.reference.branch_name} (${res.reference.city})`;
        SevaSetu.toast('IFSC directory match found!', 'success');
      } else {
        document.getElementById('ifsc-lookup-note').textContent = res.message;
        SevaSetu.toast('IFSC not in local demo directory.', 'info');
      }
    } catch (e) { SevaSetu.toast(e.message, 'error'); }
  });

  document.getElementById('banking-form')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      await ensureDraftExists();
      const res = await SevaSetu.api(`/api/applications/${appId}/banking`, {
        method: 'POST',
        body: {
          account_holder_name: document.getElementById('b-holder').value,
          ifsc_code: document.getElementById('b-ifsc').value,
          bank_name: document.getElementById('b-bank').value,
          branch_name: document.getElementById('b-branch').value,
          account_number: document.getElementById('b-acc').value,
          confirm_account_number: document.getElementById('b-acc-confirm').value,
          account_type: document.getElementById('b-type').value,
          consent_given: document.getElementById('b-consent').checked,
        },
      });
      SevaSetu.toast(`Banking validated (${res.validation.recommended_status}) — ${res.validation.issues.length} issue(s).`, res.validation.issues.length ? 'info' : 'success');
      document.getElementById('b-acc').value = '';
      document.getElementById('b-acc-confirm').value = '';
      await loadApplication();
    } catch (err) { SevaSetu.toast(err.message, 'error'); }
  });

  async function requestExternalBank(outcome) {
    try {
      const res = await SevaSetu.api(`/api/applications/${appId}/banking/verify-external`, {
        method: 'POST',
        body: { consent_given: document.getElementById('b-consent').checked, simulate_outcome: outcome },
      });
      SevaSetu.toast(`Verification result: ${res.result.status}`, res.result.ok ? 'success' : 'error');
      await loadApplication();
    } catch (e) { SevaSetu.toast(e.message, 'error'); }
  }
  document.getElementById('btn-bank-verify-ext')?.addEventListener('click', () => requestExternalBank('auto'));
  document.getElementById('btn-bank-sim-timeout')?.addEventListener('click', () => requestExternalBank('timeout'));

  // Payment handlers
  document.getElementById('btn-pay-initiate')?.addEventListener('click', async () => {
    try {
      await ensureDraftExists();
      const res = await SevaSetu.api(`/api/applications/${appId}/payments/initiate`, { method: 'POST', body: {} });
      pendingOrder = res.checkout;
      if (res.checkout.is_simulated) {
        document.getElementById('simulated-checkout-box').classList.remove('ss-hidden');
        document.getElementById('sim-order-info').textContent = `Order: ${res.checkout.order_id} • Amount: ₹${(res.checkout.amount_paise / 100).toFixed(2)} INR • Simulated mode (no real money charged).`;
      } else {
        SevaSetu.toast('Razorpay order created. Launch hosted checkout in production.', 'success');
      }
      await loadApplication();
    } catch (e) { SevaSetu.toast(e.message, 'error'); }
  });

  async function finishSimPayment(outcome) {
    if (!pendingOrder) return;
    try {
      await SevaSetu.api(`/api/applications/${appId}/payments/verify`, {
        method: 'POST',
        body: { razorpay_order_id: pendingOrder.order_id, outcome },
      });
      document.getElementById('simulated-checkout-box').classList.add('ss-hidden');
      SevaSetu.toast(`Simulated payment marked ${outcome}.`, outcome === 'paid' ? 'success' : 'info');
      await loadApplication();
    } catch (e) { SevaSetu.toast(e.message, 'error'); }
  }
  document.getElementById('sim-pay-success')?.addEventListener('click', () => finishSimPayment('paid'));
  document.getElementById('sim-pay-fail')?.addEventListener('click', () => finishSimPayment('failed'));
  document.getElementById('sim-pay-cancel')?.addEventListener('click', () => finishSimPayment('cancelled'));

  // Submit handler
  document.getElementById('btn-submit-app')?.addEventListener('click', async () => {
    if (!document.getElementById('chk-acknowledge').checked) {
      SevaSetu.toast('Please tick the acknowledgement checkbox before submitting.', 'error');
      return;
    }
    try {
      await ensureDraftExists();
      await SevaSetu.api(`/api/applications/${appId}/submit`, {
        method: 'POST',
        body: { acknowledge_validation: true },
      });
      SevaSetu.toast('Application submitted for government officer review!', 'success');
      setTimeout(() => window.location.reload(), 800);
    } catch (e) { SevaSetu.toast(e.message, 'error'); }
  });

  loadApplication().catch(e => SevaSetu.toast(e.message, 'error'));
})();
