# HIGH Academia

Prévia navegável em HTML, CSS e JavaScript. Todos os arquivos do site ficam em `dist/`.

- **Planos e cupom** ficam em `dist/catalog.js`. Os valores dos planos estão em centavos. Em `coupon`, edite o código, o percentual e a lista dos identificadores dos planos elegíveis.
- **Identidade e conteúdo** ficam em `dist/index.html` e `dist/styles.css`. As imagens ilustrativas ficam em `dist/assets/`.
- **Prévia local**. Na pasta do projeto, rode `python -m http.server 8765 --bind 127.0.0.1 --directory dist` e acesse `http://127.0.0.1:8765/`.

Para repetir o fluxo como um novo aluno, use **Reiniciar demonstração**. O navegador guarda apenas a situação da matrícula simulada e do cupom. Dados pessoais preenchidos permanecem no formulário durante a sessão.

## Imagens

O ImageGen integrado gerou as fotografias ilustrativas. Os arquivos finais são `hero.webp`, `musculacao.webp`, `cardio.webp` e `funcional.webp`, em `dist/assets/`.

- **Capa**. Fotografia horizontal e realista de uma academia brasileira contemporânea ao entardecer, com barras de treino, halteres, concreto grafite, iluminação ciano e a parte esquerda em sombra para o título.
- **Vídeo da capa**. `hero.mp4` anima a foto de abertura com aproximação e recuo suaves em um loop de oito segundos. `hero.webp` é a capa estática. O botão permite pausar e reproduzir o vídeo.
- **Galeria**. Três fotografias realistas de ambientes da mesma academia, com pesos livres, esteiras voltadas para as janelas e área funcional com kettlebells e cordas.
