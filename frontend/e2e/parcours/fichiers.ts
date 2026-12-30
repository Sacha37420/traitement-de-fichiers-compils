/** Aides propres à l'atelier de fichiers : fichiers fabriqués ici, et relecture de ce que l'app produit. */
import { readFile } from 'node:fs/promises';
import { deflateSync } from 'node:zlib';
import { expect, type Locator, type Page } from '@playwright/test';

export interface Fichier { name: string; mimeType: string; buffer: Buffer }

/** Un PDF d'une page par dimension donnée (en points) : la taille d'une page dit laquelle c'est. */
export function pdf(nom: string, pages: [number, number][]): Fichier {
  const objets = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    `<< /Type /Pages /Count ${pages.length} /Kids [${pages.map((_, i) => `${3 + 2 * i} 0 R`).join(' ')}] >>`,
  ];
  pages.forEach(([l, h], i) => {
    const dessin = `0.1 0.3 0.8 rg 20 20 ${l - 40} ${h - 40} re f`;
    objets.push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${l} ${h}] /Resources << >> /Contents ${4 + 2 * i} 0 R >>`);
    objets.push(`<< /Length ${dessin.length} >>\nstream\n${dessin}\nendstream`);
  });
  let texte = '%PDF-1.4\n';
  const positions = objets.map((o, i) => {
    const p = texte.length;
    texte += `${i + 1} 0 obj\n${o}\nendobj\n`;
    return p;
  });
  const table = texte.length;
  texte += `xref\n0 ${objets.length + 1}\n0000000000 65535 f \n`;
  texte += positions.map((p) => `${String(p).padStart(10, '0')} 00000 n \n`).join('');
  texte += `trailer\n<< /Size ${objets.length + 1} /Root 1 0 R >>\nstartxref\n${table}\n%%EOF\n`;
  return { name: `${nom}.pdf`, mimeType: 'application/pdf', buffer: Buffer.from(texte, 'latin1') };
}

function crc32(octets: Buffer): number {
  let c = 0xffffffff;
  for (const o of octets) {
    c ^= o;
    for (let k = 0; k < 8; k++) c = c & 1 ? (c >>> 1) ^ 0xedb88320 : c >>> 1;
  }
  return (c ^ 0xffffffff) >>> 0;
}

/** Une image PNG dont chaque point [rouge, vert, bleu] est donné par `couleur`. */
export function png(nom: string, largeur: number, hauteur: number, couleur: (x: number, y: number) => [number, number, number]): Fichier {
  const bloc = (type: string, donnees: Buffer) => {
    const corps = Buffer.concat([Buffer.from(type, 'latin1'), donnees]);
    const taille = Buffer.alloc(4);
    taille.writeUInt32BE(donnees.length);
    const somme = Buffer.alloc(4);
    somme.writeUInt32BE(crc32(corps));
    return Buffer.concat([taille, corps, somme]);
  };
  const entete = Buffer.alloc(13);
  entete.writeUInt32BE(largeur, 0);
  entete.writeUInt32BE(hauteur, 4);
  entete.set([8, 2, 0, 0, 0], 8);
  const lignes: number[] = [];
  for (let y = 0; y < hauteur; y++) {
    lignes.push(0);
    for (let x = 0; x < largeur; x++) lignes.push(...couleur(x, y));
  }
  return {
    name: `${nom}.png`, mimeType: 'image/png',
    buffer: Buffer.concat([
      Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
      bloc('IHDR', entete), bloc('IDAT', deflateSync(Buffer.from(lignes))), bloc('IEND', Buffer.alloc(0)),
    ]),
  };
}

export async function importer(page: Page, ...fichiers: Fichier[]): Promise<void> {
  await page.locator('.dropzone input[type=file]').setInputFiles(fichiers);
  for (const f of fichiers) await expect(carte(page, f.name)).toBeVisible();
}

/** La carte d'un fichier de l'atelier. */
export function carte(page: Page, nom: string): Locator {
  return page.locator('.fcard').filter({ has: page.locator(`.fname[title="${nom}"]`) });
}

/** Clique un bouton « Télécharger » et rend les octets reçus par l'utilisateur. */
export async function telecharger(page: Page, zone: Locator): Promise<Buffer> {
  const attendu = page.waitForEvent('download');
  await zone.getByRole('button', { name: 'Télécharger', exact: true }).click();
  return readFile(await (await attendu).path());
}

/** Largeur et hauteur écrites dans l'en-tête d'un PNG. */
export function taillePng(octets: Buffer): [number, number] {
  expect(octets.subarray(1, 4).toString('latin1'), 'signature PNG').toBe('PNG');
  return [octets.readUInt32BE(16), octets.readUInt32BE(20)];
}

/** Couleur [r, v, b, opacité] des points demandés, l'image étant décodée par le navigateur. */
export async function points(page: Page, image: Buffer, ou: [number, number][]): Promise<number[][]> {
  return page.evaluate(async ({ base64, ou }) => {
    const octets = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
    const bitmap = await createImageBitmap(new Blob([octets], { type: 'image/png' }));
    const toile = document.createElement('canvas');
    toile.width = bitmap.width;
    toile.height = bitmap.height;
    const dessin = toile.getContext('2d')!;
    dessin.drawImage(bitmap, 0, 0);
    return ou.map(([x, y]) => Array.from(dessin.getImageData(x, y, 1, 1).data));
  }, { base64: image.toString('base64'), ou });
}
