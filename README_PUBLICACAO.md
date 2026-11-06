# TechMob 4.0 — publicação gratuita para demonstração

## Arquivos
- `app.py`: aplicação Flask.
- `techmob.db`: banco SQLite inicial com dados fictícios para a demonstração.
- `requirements.txt`: dependências.
- `render.yaml` e `Procfile`: configuração de hospedagem no Render.
- `credenciais_teste.csv`: credenciais fictícias de demonstração. **Não publique este arquivo no GitHub.** O `.gitignore` já o exclui.

## Publicar gratuitamente no Render

1. Crie uma conta em https://github.com/ e outra em https://render.com/.
2. No GitHub, crie um repositório novo chamado `techmob-4-0`. Para facilitar a apresentação, pode ser público, mas não coloque dados reais ou credenciais.
3. Extraia este ZIP no computador. Abra a pasta `TechMob_Flask_Online`.
4. Envie para o repositório GitHub todos os arquivos da pasta, **exceto `credenciais_teste.csv`**. O `.gitignore` também evita o envio desse arquivo caso você use Git.
   - Importante: mantenha `techmob.db`, `app.py`, `requirements.txt`, `render.yaml` e `Procfile` no repositório.
5. Entre no Render, escolha **New + > Blueprint** (ou Web Service) e conecte sua conta GitHub.
6. Selecione o repositório `techmob-4-0`. O Render deve detectar o `render.yaml`. Confirme a criação do serviço gratuito.
7. Aguarde o deploy terminar. O Render mostrará uma URL `https://...onrender.com`. Abra-a e teste o login.
8. Para cada atualização, envie os arquivos alterados ao GitHub; o Render fará novo deploy.

## Atenção sobre o plano gratuito
- O serviço gratuito do Render pode suspender após período sem acesso e pode demorar um pouco para abrir na primeira visita.
- O armazenamento local do serviço gratuito é temporário. Esta versão restaura o banco de demonstração incluído no repositório quando a instância inicia sem banco em `/tmp`. Portanto, cadastros e alterações feitos durante a apresentação podem ser perdidos após reinicialização, suspensão/recriação ou novo deploy.
- Use apenas dados fictícios. Não cadastre dados pessoais reais de colaboradores.
- Para dados que precisem permanecer salvos, será necessário migrar o banco para PostgreSQL hospedado ou contratar armazenamento persistente.

## Login
As 50 contas de teste estão no arquivo privado `credenciais_teste.csv`. Consulte-o localmente. Não envie esse arquivo ao GitHub nem compartilhe senhas publicamente. Entre inicialmente com uma conta de perfil Administrador para criar usuários adicionais pela tela Usuários.

## Teste local opcional
```bash
py -m pip install -r requirements.txt
py app.py
```
Acesse `http://127.0.0.1:5000`.
