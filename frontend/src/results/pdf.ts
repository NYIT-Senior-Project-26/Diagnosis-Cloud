// 4.4 Doctor-Facing PDF Export: a one-page A4 summary of the check, built from the
// triage result and answers in memory. Shared from 4.5; the file is written to the
// app's cache only for sharing and deleted after.
import { Asset } from 'expo-asset';
import { File, Paths } from 'expo-file-system';
import * as Print from 'expo-print';
import { Platform } from 'react-native';

import { OTCResult, PredictionResult, TOP_PROVIDERS } from '@/api/client';
import { medicationLabel } from '@/chat/format';
import { DURATIONS, formatAnswer, getAllFollowUps, SEVERITIES, TRENDS } from '@/intake/content';
import { buildPredictInput, highRiskSummary } from '@/intake/request';
import { IntakeAnswers, ProviderSearchResult } from '@/intake/state';
import { Profile } from '@/profile/state';
import { colors as theme, triageTones } from '@/theme';
import { MONTHS } from './dates';
import { capitalize, otcView } from './otc';
import { cachedListing } from './providerListings';
import { LIKELIHOOD, URGENCY } from './urgency';


/** A4 in points, as in the Figma frame. */
const PAGE = { width: 595, height: 842 };


/** e.g. "DiagnosisCloud_Summary_Nov22.pdf" (4.5 in Figma). */
export function pdfFileName(date = new Date()) {
  return `DiagnosisCloud_Summary_${MONTHS[date.getMonth()]}${date.getDate()}.pdf`;
}

/** The section that follows the triage level: OTC options (self-care) or nearby providers. */
export interface CareSection {
  title: string;
  items: { name: string; detail: string }[];
  /** Warnings or caveats printed under the list. */
  notes: string[];
}

/**
 * Self-care: the OTC products from the screening (never "recommended": the backend clears none).
 * See a doctor: the providers from the last Find care search, if there was one.
 * Emergency: nothing.
 */
export function careSection(
  result: PredictionResult,
  otc: OTCResult | null,
  providers: ProviderSearchResult | null,
): CareSection | null {
  if (result.urgency === 'self_care') {
    if (!otc) return null;
    const view = otcView(result, otc);
    if (view.kind !== 'products' || view.products.length === 0) return null;
    return {
      title: 'OTC OPTIONS FOUND FOR THESE SYMPTOMS (NOT A PRESCRIPTION)',
      items: view.products.map((p) => ({
        name: p.name,
        detail: [`NDC ${p.ndc}`, p.matchedSymptoms.length > 0 && `for ${p.matchedSymptoms.join(', ')}`, p.combination && 'several active ingredients']
          .filter(Boolean)
          .join(' · '),
      })),
      notes: [
        ...view.interactions.map((i) => `Possible interaction: ${capitalize(i.ingredient)} with ${i.medication} (DDInter).`),
        ...view.labelWarnings.map((w) => `Label warning: ${w.message}`),
        ...view.sharedIngredients.map((name) => `${capitalize(name)} is in more than one product listed.`),
        'Found by matching the symptoms to FDA drug labels and screened against the reported allergies and medications. Not reviewed by a pharmacist or doctor.',
      ],
    };
  }
  if (result.urgency === 'see_doctor' && providers) {
    const { zip, data } = providers;
    if (data.providers.length === 0) return null;
    return {
      title: `NEARBY PROVIDERS · ${data.specialty.toUpperCase()} NEAR ${zip}`,
      // The same providers as Find care: closed ones (per Google) left out, websites where found.
      items: data.providers
        .filter((p) => !cachedListing(p.npi)?.permanently_closed)
        .slice(0, TOP_PROVIDERS)
        .map((p) => ({
          name: p.credential ? `${p.name}, ${p.credential}` : p.name,
          detail: [p.specialty, p.address, p.phone, cachedListing(p.npi)?.website, p.last_updated && `listing updated ${p.last_updated}`]
            .filter(Boolean)
            .join(' · '),
        })),
      notes: ['From the NPI Registry (CMS): active listings only, closest to the ZIP first. Listings can still be out of date; call to check they’re taking new patients.'],
    };
  }
  return null;
}

/** Everything the summary shows, as plain values (used by the 4.5 preview and the PDF). */
export function summaryContent(
  result: PredictionResult,
  answers: IntakeAnswers,
  profile: Profile,
  otc: OTCResult | null = null,
  providers: ProviderSearchResult | null = null,
) {
  const input = buildPredictInput(answers, profile);
  const urgency = URGENCY[result.urgency];
  const now = new Date();
  const duration = DURATIONS.find((d) => d.id === answers.duration);
  const trend = TRENDS.find((t) => t.id === answers.trend);

  const followUps: [string, string][] = getAllFollowUps(answers)
    .map((q): [string, string] => [q.summaryLabel, formatAnswer(answers.followUps[q.id])])
    .filter(([, answer]) => answer);
  followUps.push(['Severity', SEVERITIES.find((s) => s.id === answers.severity)?.label ?? '—']);
  if (duration || trend) {
    followUps.push(['Duration / trend', [duration?.label, trend?.summary].filter(Boolean).join(' · ')]);
  }
  if (answers.highRisk) followUps.push(['High-risk group', highRiskSummary(answers.highRisk)]);

  const profileParts = [
    profile.allergies.length > 0 && `Allergies: ${profile.allergies.map((a) => `${a.name} (${a.category.toLowerCase()})`).join(', ')}`,
    profile.medications.length > 0 &&
      `Medications: ${profile.medications.map((m) => (m.details ? medicationLabel(m.details) : m.name)).join('; ')}`,
    profile.conditions.length > 0 && `Conditions: ${profile.conditions.join(', ')}`,
    profile.bloodPressure && `Blood pressure: ${profile.bloodPressure}`,
    profile.smoking && `Smoking: ${profile.smoking}`,
  ].filter((p): p is string => !!p);

  return {
    date: `${MONTHS[now.getMonth()]} ${now.getDate()}, ${now.getFullYear()}`,
    time: now.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' }),
    patient: [input.age !== undefined ? String(input.age) : '', profile.sex ?? ''].filter(Boolean).join(' · '),
    headline: result.next_step,
    triage: { label: result.next_step, color: triageTones[urgency.pill.tone].color },
    specialty: result.recommended_specialty,
    complaint: answers.complaint.trim() || input.symptoms.join(', '),
    symptoms: input.symptoms,
    followUps,
    conditions: result.conditions.map((c) => ({ name: c.name, likelihood: LIKELIHOOD[c.likelihood].label })),
    profile: profileParts.length > 0 ? profileParts.join('  ·  ') : 'None reported',
    care: careSection(result, otc, providers),
  };
}

type Summary = ReturnType<typeof summaryContent>;

/** User-typed text ends up in the HTML, so everything is escaped. */
function esc(text: string) {
  return text.replace(/[&<>"']/g, (ch) => `&#${ch.charCodeAt(0)};`);
}

/** The logo as a data URI, so the PDF doesn't need network or file access. */
export async function logoDataUri() {
  const asset = Asset.fromModule(require('../../assets/images/logo.png'));
  await asset.downloadAsync();
  if (Platform.OS === 'web') {
    // No file system in the browser: read the served image instead
    const blob = await (await fetch(asset.uri)).blob();
    return new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result as string);
      reader.onerror = () => reject(reader.error);
      reader.readAsDataURL(blob);
    });
  }
  const base64 = await new File(asset.localUri ?? asset.uri).base64();
  return `data:image/png;base64,${base64}`;
}

/**
 * Web only: opens the summary in a new tab and shows the browser's print dialog, where
 * "Save as PDF" is one of the printers. The tab is opened before `html` is ready, so the
 * browser treats it as part of the click and doesn't block it as a pop-up.
 */
export async function printInBrowser(html: Promise<string>) {
  const tab = window.open('', '_blank');
  if (!tab) throw new Error('Pop-up blocked');
  try {
    const page = await html;
    tab.onload = () => {
      tab.focus();
      tab.print();
    };
    tab.document.write(page);
    tab.document.close();
  } catch (e) {
    tab.close();
    throw e;
  }
}

export function summaryHtml(s: Summary, logo: string) {
  const followUps = s.followUps
    .map(([q, a], i) => `<tr class="${i % 2 === 0 ? 'alt' : ''}"><td class="q">${esc(q)}</td><td class="a">${esc(a)}</td></tr>`)
    .join('');
  const conditions = s.conditions
    .map(
      (c, i) =>
        `<tr><td class="${i === 0 ? 'top' : ''}">${i + 1}. ${esc(c.name)}</td><td class="lvl">${esc(c.likelihood)}</td></tr>`,
    )
    .join('');

  const care = s.care
    ? `<h2>${esc(s.care.title)}</h2>
  <table class="care">${s.care.items
    .map((item) => `<tr><td><b>${esc(item.name)}</b><br/><span>${esc(item.detail)}</span></td></tr>`)
    .join('')}</table>
  ${s.care.notes.map((n) => `<p class="note">${esc(n)}</p>`).join('')}`
    : '';

  return `<!doctype html>
<html><head><meta charset="utf-8"/>
<style>
  @page { size: A4; margin: 0; }
  * { box-sizing: border-box; }
  html, body { margin: 0; height: 100%; }
  body { font-family: Inter, -apple-system, Roboto, Helvetica, Arial, sans-serif; color: ${theme.textPrimary}; }
  .page { display: flex; flex-direction: column; gap: 14px; min-height: 100%; padding: 36px 40px; }
  .head { display: flex; justify-content: space-between; align-items: center; }
  .logo { position: relative; width: 150px; height: 29px; overflow: hidden; }
  .logo img { position: absolute; left: -13.29%; top: -152.34%; width: 126.35%; height: 431.42%; }
  .title { text-align: right; }
  .title b { display: block; font-size: 14px; }
  .title span { font-size: 9px; color: ${theme.textSecondary}; }
  .rule { height: 1px; background: ${theme.borderDefault}; }
  .facts { display: flex; gap: 24px; font-weight: 600; }
  .facts small { display: block; font-size: 8px; color: ${theme.textSecondary}; margin-bottom: 2px; }
  .facts div { font-size: 11px; }
  h2 { margin: 0; font-size: 11px; font-weight: 700; color: ${theme.brandPrimary}; }
  p { margin: 0; font-size: 10.5px; line-height: 1.45; }
  table { width: 100%; border-collapse: collapse; }
  .answers-box { border: 1px solid ${theme.borderDefault}; border-radius: 6px; overflow: hidden; }
  .answers { font-size: 10px; }
  .answers td { padding: 6px 10px; width: 50%; vertical-align: top; }
  .answers tr.alt { background: ${theme.bgCanvas}; }
  .answers .q { color: ${theme.textSecondary}; }
  .answers .a { font-weight: 500; }
  .conds td { padding: 3px 0; font-size: 10.5px; }
  .conds td.top { font-weight: 600; }
  .conds td.lvl { text-align: right; font-size: 10px; font-weight: 600; color: ${theme.brandPrimary}; }
  .care td { padding: 4px 0; font-size: 10.5px; border-bottom: 1px solid ${theme.borderDefault}; }
  .care td span { font-size: 9.5px; color: ${theme.textSecondary}; }
  .note { font-size: 9px; color: ${theme.textSecondary}; }
  .spacer { flex: 1; }
  .foot { font-size: 8.5px; line-height: 1.4; color: ${theme.textSecondary}; }
</style></head>
<body><div class="page">
  <div class="head">
    <div class="logo"><img src="${logo}" alt="DiagnosisCloud"/></div>
    <div class="title"><b>Symptom Check Summary</b><span>Generated ${esc(s.date)}</span></div>
  </div>
  <div class="rule"></div>
  <div class="facts">
    <div><small>AGE / SEX</small>${esc(s.patient || '—')}</div>
    <div><small>SESSION DATE</small>${esc(`${s.date}, ${s.time}`)}</div>
    <div><small>TRIAGE LEVEL</small><span style="color:${s.triage.color}">${esc(s.triage.label)}</span></div>
  </div>

  <h2>CHIEF COMPLAINT</h2>
  <p>${esc(s.complaint)}</p>

  <h2>FOLLOW-UP ANSWERS</h2>
  <div class="answers-box"><table class="answers">${followUps}</table></div>

  <h2>TOP POSSIBLE CONDITIONS (LIKELIHOOD)</h2>
  <table class="conds">${conditions}</table>

  ${care}

  <h2>PATIENT PROFILE</h2>
  <p>${esc(s.profile)}</p>

  <div class="spacer"></div>
  <div class="rule"></div>
  <div class="foot">This report was generated by DiagnosisCloud from patient-entered information and is not a
  medical diagnosis. Likelihood levels reflect how well the reported symptoms fit each condition.</div>
</div></body></html>`;
}

/** Writes the PDF to the cache under its Figma file name. Delete it when done (`file.delete()`). */
export async function createSummaryPdf(html: string) {
  const { uri } = await Print.printToFileAsync({ html, ...PAGE, margins: { top: 0, bottom: 0, left: 0, right: 0 } });
  const file = new File(Paths.cache, pdfFileName());
  if (file.exists) file.delete();
  await new File(uri).move(file);
  return file;
}

export { PAGE as PDF_PAGE };
