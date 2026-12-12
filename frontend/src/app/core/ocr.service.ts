import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';
import { apiUrl } from './env';
import { OcrResponse } from './mistral-ocr.util';

/** Poids maximal d'un document envoyé à l'OCR (même limite que le serveur, OCR_MAX_OCTETS). */
export const OCR_MAX_OCTETS = 20 * 1024 * 1024;

/**
 * Échec de l'OCR. `manageUrl` (chemin absolu de l'origine, ex. `/oauth-hub/ai?app=…`)
 * est présent quand l'IA de l'app n'est pas activée pour ce compte ou que son crédit
 * est épuisé : l'interface en fait un lien « Activer l'IA de cette application ».
 */
export class OcrError extends Error {
  constructor(message: string, readonly manageUrl: string | null = null) {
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
  // Erreur de l'IA du lab : { code: "ai_…", detail, manage_url? }.
  if (typeof body.code === 'string' && body.code.startsWith('ai_') && typeof body.detail === 'string') {
    const manage = typeof body.manage_url === 'string' && body.manage_url.startsWith('/')
      && !body.manage_url.startsWith('//') ? body.manage_url : null;
    return new OcrError(body.detail, manage);
  }
  switch (e.status) {
    case 0: return new OcrError('Serveur injoignable.');
    case 401: case 403: return new OcrError('Connexion requise (ou accès refusé).');
    case 413: return new OcrError('Document trop volumineux pour l\'OCR (limite 20 Mo).');
  }
  const msg = body.error;
  return new OcrError(typeof msg === 'string' && msg ? msg : `Erreur du serveur (${e.status}).`);
}
