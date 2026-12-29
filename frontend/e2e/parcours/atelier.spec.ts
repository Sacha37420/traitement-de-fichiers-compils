import { expect, test } from '@playwright/test';
import { ouvrir, surveiller, unique } from './outils';
import { carte, importer, pdf, png, points, taillePng, telecharger } from './fichiers';

// L'atelier est public : tout se joue ici sans compte.
test.use({ storageState: { cookies: [], origins: [] } });

test('sans compte, on retire et réordonne les pages d’un PDF puis on les récupère en images, sans rien envoyer', async ({ page }) => {
  const veille = surveiller(page);
  const envois: string[] = [];
  page.on('request', (r) => { if (r.method() !== 'GET') envois.push(`${r.method()} ${r.url()}`); });
  const nom = unique('dossier');

  await ouvrir(page, 'atelier');
  await expect(page.getByText(/Mode hors connexion/)).toBeVisible();
  await importer(page, pdf(nom, [[200, 300], [210, 310], [220, 320]]));

  await carte(page, `${nom}.pdf`).getByRole('button', { name: 'Réorganiser / supprimer des pages' }).click();
  const gestion = page.locator('app-pdf-page-manager');
  const appliquer = gestion.getByRole('button', { name: 'Appliquer' });
  // Actif seulement quand toutes les pages sont lues.
  await expect(appliquer).toBeEnabled();
  await expect(gestion.getByText('3 page(s) conservée(s)')).toBeVisible();
  await gestion.locator('.pm-page').filter({ hasText: 'p.2' }).getByTitle('Supprimer').click();
  await gestion.locator('.pm-page').filter({ hasText: 'p.3' }).getByTitle('Reculer').click();
  await expect(gestion.locator('.pm-num')).toHaveText(['p.3', 'p.1']);
  await appliquer.click();
  await expect(carte(page, `${nom}.pdf`)).toContainText('1 op.');

  await carte(page, `${nom}.pdf`).getByRole('button', { name: 'Convertir en images (1 par page)' }).click();
  await page.locator('.modal-sm').getByRole('button', { name: 'Appliquer' }).click();
  await expect(carte(page, `${nom}-p2.png`)).toBeVisible();
  await expect(carte(page, `${nom}-p3.png`)).toHaveCount(0);

  // Deux pixels par point : l'ancienne page 3 est devenue la première, la page 1 la seconde.
  expect(taillePng(await telecharger(page, carte(page, `${nom}-p1.png`)))).toEqual([440, 640]);
  expect(taillePng(await telecharger(page, carte(page, `${nom}-p2.png`)))).toEqual([400, 600]);
  expect(envois, 'rien ne quitte le navigateur').toEqual([]);
  veille.verifier();
});

test('sans compte, on recadre une image et on rend son fond transparent, mais l’OCR et l’enregistrement demandent de se connecter', async ({ page }) => {
  const veille = surveiller(page);
  const nom = unique('logo');
  await ouvrir(page, 'atelier');
  // Fond blanc, rectangle rouge de x = 30 à 69 et de y = 10 à 39.
  await importer(page, png(nom, 100, 50, (x, y) => (x >= 30 && x < 70 && y >= 10 && y < 40 ? [220, 0, 0] : [255, 255, 255])));
  const image = carte(page, `${nom}.png`);

  await image.getByRole('button', { name: 'Recadrer', exact: true }).click();
  const cadre = page.locator('app-image-crop-overlay');
  // Le cadre proposé garde 80 % du centre ; il n'existe qu'une fois l'image chargée.
  await expect(cadre.locator('.crop-rect')).toHaveAttribute('style', /width:\s*[1-9]/);
  await cadre.getByRole('button', { name: 'Recadrer', exact: true }).click();
  await expect(image).toContainText('1 op.');

  await image.getByRole('button', { name: 'Rendre une couleur transparente' }).click();
  await page.locator('.modal-sm').getByRole('button', { name: 'Appliquer' }).click();
  await expect(image).toContainText('2 op.');

  const produit = await telecharger(page, image);
  expect(taillePng(produit)).toEqual([80, 40]);
  // Le cadre commence en (10, 5) : le rectangle rouge va maintenant de x = 20 à 59 et de y = 5 à 34.
  const [coin, avant, debut, fin, apres] = await points(page, produit, [[0, 0], [19, 20], [20, 5], [59, 34], [60, 20]]);
  expect(debut).toEqual([220, 0, 0, 255]);
  expect(fin).toEqual([220, 0, 0, 255]);
  expect([coin[3], avant[3], apres[3]], 'fond blanc devenu transparent').toEqual([0, 0, 0]);

  await expect(image.getByRole('button', { name: 'Enregistrer', exact: true })).toBeDisabled();
  await image.getByRole('button', { name: /^OCR/ }).click();
  await expect(page.getByRole('heading', { name: 'Connexion requise' })).toBeVisible();
  veille.verifier();
});

test('sans compte, on fusionne deux PDF dans l’ordre choisi', async ({ page }) => {
  const veille = surveiller(page);
  const premier = unique('annexe');
  const second = unique('courrier');
  await ouvrir(page, 'atelier');
  await importer(page, pdf(premier, [[200, 300]]), pdf(second, [[210, 310], [220, 320]]));
  await carte(page, `${premier}.pdf`).locator('.pick input').check();
  await carte(page, `${second}.pdf`).locator('.pick input').check();
  await page.getByRole('button', { name: 'Fusionner les PDF sélectionnés' }).click();

  const ordre = page.locator('.merge-list li');
  await expect(ordre.locator('.mname')).toHaveText([`${premier}.pdf`, `${second}.pdf`]);
  await ordre.filter({ hasText: second }).locator('button', { hasText: '▲' }).click();
  await expect(ordre.locator('.mname')).toHaveText([`${second}.pdf`, `${premier}.pdf`]);
  await page.locator('.modal-sm').getByRole('button', { name: 'Fusionner', exact: true }).click();

  await carte(page, 'fusion.pdf').getByRole('button', { name: 'Convertir en images (1 par page)' }).click();
  await page.locator('.modal-sm').getByRole('button', { name: 'Appliquer' }).click();
  await expect(carte(page, 'fusion-p3.png')).toBeVisible();
  const tailles: [number, number][] = [];
  for (const n of [1, 2, 3]) tailles.push(taillePng(await telecharger(page, carte(page, `fusion-p${n}.png`))));
  expect(tailles).toEqual([[420, 620], [440, 640], [400, 600]]);
  veille.verifier();
});
