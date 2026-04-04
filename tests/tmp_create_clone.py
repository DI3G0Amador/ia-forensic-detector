import os
import sys
from PIL import Image
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'backend'))
from app.services.forense import analyze_image

# Carrega uma foto real
img_path = r'tests\images\real\img1.jpg'
img = Image.open(img_path)

# Cria um clone (Copy-Move): copia um bloco de 200x200 pixels
block = img.crop((100, 100, 300, 300))
# Cola o bloco em outra região distante da imagem original
img.paste(block, (500, 500))

# Salva a imagem fraudada
out_dir = r'tests\images\cloned'
os.makedirs(out_dir, exist_ok=True)
out_path = os.path.join(out_dir, 'img_cloned.jpg')
img.save(out_path, quality=95)

# Passa pelo motor forense
with open(out_path, 'rb') as f:
    data = f.read()

print("Analise da Imagem Fraudada (Photoshop Clonagem Múltipla):")
res = analyze_image(data)
for k, v in res.items():
    if k != 'ela_heatmap_full':
        print(f"{k}: {v}")
