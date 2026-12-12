import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';
import { apiUrl } from './env';
import { OcrResponse } from './mistral-ocr.util';
import { readAiError } from '../shared/lab-ai/lab-ai';

/** Poids maximal d'un document envoyé à l'OCR (même limite que le serveur, OCR_MAX_OCTETS). */
export const OCR_MAX_OCTETS = 20 * 1024 * 1024;

/**
 * Échec de l'OCR. `aiError` est le corps brut d'une erreur de l'IA du lab
 * (`{"code": "ai_…", "detail", "manage_url"?, "manage_label"?, "state"?}`, contrat
 * modal-ia I3 v7) quand le serveur en a rendu un : l'interface le passe tel quel à
 * `<app-ai-error>` (phrase et lien venus du serveur, aucun libellé écrit ici).
 */
export class OcrError extends Error {
  constructor(message: string, readonly aiError: unknown = null) {
    super(message);
  }
}

/**
 * OCR par le serveur (`POST /api/ocr/`), qui passe par l'IA du lab (Modal, avec le
 * compte de l'utilisateur connecté). Aucune clé n'est saisie ni gardée par l'app ;
 * le navigateur ne joint jamais le fournisseur ni oauth-hub. Le jeton est joint par
 * `authInterceptor`.
 */
@Injectable({ providedIn: 'root' })
export class OcrService {
  private http = inject(HttpClient);

  /** OCR d'un document par le serveur. Rejette avec une `OcrError` lisible. */
  async run(blob: Blob, mime: string, name: string): Promise<OcrResponse> {
    if (blob.size > OCR_MAX_OCTETS) {
      throw new OcrError('Document trop volumineux pour l\'OCR (limite 20 Mo).');
    }
    const fd = new FormData();
    fd.append('file', new File([blob], name, { type: mime }));
    try {
      return await firstValueFrom(this.http.post<OcrResponse>(`${apiUrl()}/api/ocr/`, fd));
    } catch (e) {
      throw ocrError(e);
    }
  }
}

function ocrError(e: unknown): OcrError {
  if (!(e instanceof HttpErrorResponse)) return new OcrError('OCR impossible.');
  const body = (e.error && typeof e.error === 'object') ? e.error : {};
  // Erreur de l'IA du lab : corps `ai_*` (lu par le lecteur commun, shared/lab-ai).
  const ai = readAiError(e);
  if (ai) return new OcrError(ai.detail, e.error);
  switch (e.status) {
    case 0: return new OcrError('Serveur injoignable.');
    case 401: case 403: return new OcrError('Connexion requise (ou accès refusé).');
    case 413: return new OcrError('Document trop volumineux pour l\'OCR (limite 20 Mo).');
  }
  const msg = body.error;
  return new OcrError(typeof msg === 'string' && msg ? msg : `Erreur du serveur (${e.status}).`);
}
