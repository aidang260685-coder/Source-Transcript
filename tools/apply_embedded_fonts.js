const fs = require('fs');
const path = require('path');

const fontCss = fs.readFileSync(path.join(__dirname, 'montserrat_embedded.css'), 'utf8').trim();

const targetFiles = [
  path.join(__dirname, '..', 'output', 'Bien_Ban_Hop_Review_Nghiem_Thu_He_Thong_AMIS_TFLEX_Nido_28-11-2026.html'),
  path.join(__dirname, '..', 'output', 'Bien_Ban_Hop_Review_Nghiem_Thu_AMIS_TFLEX_Nido_Rut_Gon.html'),
  path.join(__dirname, '..', 'doc', 'transcripts', 'Bien_Ban_Hop_Review_Nghiem_Thu_He_Thong_AMIS_TFLEX_Nido_28-11-2026.html'),
  path.join(__dirname, '..', 'doc', 'transcripts', 'Bien_Ban_Hop_Review_Nghiem_Thu_AMIS_TFLEX_Nido_Rut_Gon.html')
];

const oldImport = "@import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@400;500;600;700&display=swap');";

for (const file of targetFiles) {
  if (!fs.existsSync(file)) {
    console.log('Skipping (not found):', file);
    continue;
  }
  let content = fs.readFileSync(file, 'utf8');
  if (content.includes(oldImport)) {
    content = content.replace(oldImport, fontCss);
  } else if (!content.includes('data:font/woff2;base64')) {
    // If not found, replace the first @import
    content = content.replace(/@import\s+url\([^)]+\);/, fontCss);
  }
  // Also adjust h1 font-weight to 700 if 800
  content = content.replace(/h1\s*\{([^}]+)font-weight:\s*800;/g, 'h1 {$1font-weight: 700;');
  
  fs.writeFileSync(file, content, 'utf8');
  console.log('Updated:', path.basename(file));
}
