import { expect, test, type Page } from '@playwright/test';
import { ouvrir, surveiller, unique } from './outils';
import { carte, importer, png, telecharger, type Fichier } from './fichiers';

const image = (nom: string, bleu: number) => png(nom, 40, 30, (x, y) => [x * 6, y * 8, bleu]);

/** Enregistre un fichier de l'atelier sur le serveur et rend l'adresse directe de ses octets. */
async function enregistrer(page: Page, fichier: Fichier): Promise<string> {
  const reponse = page.waitForResponse((r) => r.request().method() === 'POST' && r.url().endsWith('/api/fichiers/'));
  await carte(page, fichier.name).getByRole('button', { name: 'Enregistrer', exact: true }).click();
  const recu = await reponse;
  expect(recu.status()).toBe(201);
  await expect(page.getByText(`« ${fichier.name} » envoyé au serveur.`)).toBeVisible();
  return new URL((await recu.json()).fichier_url, page.url()).href;
}

const ligne = (page: Page, nom: string) => page.locator('.mf-table tr').filter({ hasText: nom });

test('un fichier enregistré se retrouve à l’identique, reste fermé aux autres, et disparaît une fois supprimé', async ({ page, browser }) => {
  const veille = surveiller(page);
  const nom = unique('facture');
  const temoin = unique('photo');
  const fichier = image(nom, 200);
  const autre = image(temoin, 10);

  await ouvrir(page, 'atelier');
  await importer(page, fichier, autre);
  const adresse = await enregistrer(page, fichier);
  await enregistrer(page, autre);

  await ouvrir(page, 'mes-fichiers');
  await expect(ligne(page, temoin)).toBeVisible();
  const relu = await telecharger(page, ligne(page, nom));
  expect(relu.equals(fichier.buffer), 'octets identiques à ceux déposés').toBe(true);

  // La même adresse, sans compte : refusée.
  const contexte = await browser.newContext({ storageState: { cookies: [], origins: [] } });
  const visiteur = await contexte.newPage();
  await visiteur.goto(`${process.env.ESSAI_API_URL}api/me/`);
  const statut = await visiteur.evaluate(async (url) => (await fetch(url)).status, adresse);
  expect([401, 403]).toContain(statut);
  await contexte.close();

  await ligne(page, nom).getByRole('button', { name: 'Ouvrir dans l\'atelier' }).click();
  await expect(page).toHaveURL(/\/atelier$/);
  await expect(page.locator('.fcard').filter({ hasText: nom })).toBeVisible();

  await page.getByRole('link', { name: /Mes fichiers/ }).click();
  await ligne(page, nom).getByRole('button', { name: 'Supprimer', exact: true }).click();
  await ligne(page, nom).getByRole('button', { name: 'Annuler' }).click();
  await ligne(page, nom).getByRole('button', { name: 'Supprimer', exact: true }).click();
  await ligne(page, nom).getByRole('button', { name: 'Oui, supprimer' }).click();
  await expect(page.getByText(/» supprimé\./)).toBeVisible();
  await page.reload();
  // L'autre fichier, toujours là, prouve que la liste est chargée.
  await expect(ligne(page, temoin)).toBeVisible();
  await expect(ligne(page, nom)).toHaveCount(0);
  veille.verifier();
});

test('le partage d’un fichier par email est gardé puis retiré, et une adresse invalide est refusée', async ({ page }) => {
  const veille = surveiller(page);
  const nom = unique('plan');
  const fichier = image(nom, 90);
  const voisin = `${unique('voisin').replace(' ', '-')}@ssolab.local`;
  await ouvrir(page, 'atelier');
  await importer(page, fichier);
  await enregistrer(page, fichier);

  await ouvrir(page, 'mes-fichiers');
  await ligne(page, nom).getByRole('button', { name: /^\s*Partager/ }).click();
  const panneau = page.locator('.share-panel');
  await expect(panneau.getByText('Pas encore partagé.')).toBeVisible();
  const partager = async (email: string) => {
    await panneau.getByPlaceholder('email@exemple.com').fill(email);
    await panneau.getByRole('button', { name: 'Partager' }).click();
  };
  await partager('voisin');
  await expect(page.getByText('Adresse email invalide.')).toBeVisible();
  // Celle-ci passe le contrôle de l'écran : c'est le serveur qui refuse.
  await partager('voisin@');
  await expect(page.getByText(/^\s*Partage impossible/)).toBeVisible();
  await expect(panneau.getByText('Pas encore partagé.')).toBeVisible();

  await partager(voisin);
  await expect(panneau.locator('.share-list li')).toContainText([voisin]);
  await page.reload();
  await expect(ligne(page, nom).getByRole('button', { name: /Partager\s*\(1\)/ })).toBeVisible();
  await ligne(page, nom).getByRole('button', { name: /Partager/ }).click();
  await panneau.locator('.share-list li').filter({ hasText: voisin }).getByRole('button', { name: 'Retirer' }).click();
  await expect(panneau.getByText('Pas encore partagé.')).toBeVisible();
  await page.reload();
  await expect(ligne(page, nom).getByRole('button', { name: /^\s*Partager\s*$/ })).toBeVisible();
  veille.verifier();
});
