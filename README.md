# Top 10 Vôlei Feminino

Site de fã com o ranking das dez melhores da temporada e da semana, geral e por posição, em todas as ligas ou em cada uma: Superliga, Serie A1 italiana, liga russa, LOVB e Superliga chinesa. Atualiza sozinho toda segunda-feira de manhã.

## Colocar no ar (só na primeira vez)

1. **Criar o repositório.** Abra https://github.com/new, dê um nome (por exemplo `top10`), marque **Public** e clique em **Create repository**.
2. **Enviar os arquivos.** Na página que abrir, clique em **uploading an existing file**. Descompacte o .zip, entre na pasta `ranking-volei`, selecione tudo o que está dentro dela e arraste para o navegador. Espere carregar e clique em **Commit changes**.
3. **Ligar o site.** Vá em **Settings → Pages** e, em **Source**, escolha **GitHub Actions**.
4. **Ligar a automação.** Volte em **Code**, clique em **Add file → Create new file**. No nome, digite exatamente `.github/workflows/atualizar.yml`. Abra o arquivo `atualizar.yml` da pasta em um editor de texto, copie tudo, cole ali e clique em **Commit changes**.
5. **Fazer a primeira coleta.** Vá em **Actions → Atualizar ranking → Run workflow → Run workflow**. Ela busca a temporada inteira e deve levar de 20 a 40 minutos.
6. O endereço é `https://SEU-USUARIO.github.io/NOME-DO-REPOSITORIO/`.

## Ajustes sem programar

Edite pelo próprio GitHub (abra o arquivo e clique no lápis). O site recalcula em poucos minutos.

| Quero mudar | Arquivo |
|---|---|
| Nome do site, pesos, mínimos | `config.json` |
| Pódios do Mundial de Clubes, que dão pontos às ligas | `config.json`, em `mundial_de_clubes` |
| Nome de uma jogadora | `nomes_manuais.csv` |
| Posição de uma jogadora (P, O, C, L ou V) | `posicoes_manuais.csv` |

Exemplo de linha em `posicoes_manuais.csv`: `BR,Sesi Bauru,Fingall,O`

Jogadoras com bastante volume e sem posição aparecem no fim do registro da etapa "Coletar os jogos e calcular", em **Actions**, já no formato do arquivo.

## Se algo falhar

- **Uma liga falhou:** as outras seguem, os dados antigos ficam e o site avisa no ranking dessa liga.
- **Erro 403 ou "recusou o acesso":** o site bloqueou o GitHub. Não tente contornar; peça autorização à liga.
- **Nova temporada:** apague os arquivos `.json` da pasta `dados` e troque em `config.json` a `temporada`, o `primeiro_jogo` (Itália), o `campeonato` (Rússia) e o `calendario` e `ano` (EUA) e o `inicio` e `fim` (China).

## Turquia

O site da liga turca recusou o acesso do robô. Só volte a incluí-la com autorização, acrescentando em `config.json`, dentro de `ligas`:
`"TR": {"nome": "Sultanlar Ligi", "pais": "Turquia", "fonte": "https://sultanlar.volleystation.com/en/"},`

## Todo ano, depois do Mundial de Clubes

Em `config.json`, acrescente a nova edição em `mundial_de_clubes` e apague a mais antiga, para manter sempre as três últimas. Use a sigla da liga (BR, IT, TR, RU, US, CN) ou `null` para países fora do ranking.

## Cuidados

O coletor se identifica como projeto de fã, respeita o robots.txt e espera entre uma página e outra. Se uma liga pedir a retirada dos dados, remova-a de `config.json`.
