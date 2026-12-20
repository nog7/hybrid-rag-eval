# Base de Conhecimento e FAQ do Suporte Técnico

## Como rotacionar ou revogar uma chave de API comprometida?
No console administrativo, acesse Segurança > Chaves de API e clique em "Revogar Imediatamente". A revogação propaga em todas as regiões de borda em até 30 segundos, encerrando qualquer requisição que tente reutilizar o token antigo.

## A plataforma suporta Single Sign-On (SSO) corporativo?
Sim. Contas nos planos Growth e Enterprise suportam autenticação SSO via SAML 2.0 e OpenID Connect (OIDC), com provisionamento automático de usuários e grupos via SCIM 2.0 compatível com Microsoft Entra ID, Okta e Google Workspace.

## Por quanto tempo ficam retidos os logs de auditoria de consultas?
Logs de auditoria (usuário, timestamp, chunks recuperados, latência e status da verificação de citações) ficam disponíveis para consulta no painel por 90 dias no plano Starter, 180 dias no plano Growth e 365 dias no plano Enterprise, com exportação contínua opcional para BigQuery ou S3.

## Como solicitar aumento temporário de cota de requisições (burst)?
Clientes Enterprise podem solicitar aumento temporário de até 3x na cota de requisições por minuto abrindo chamado com 48 horas de antecedência antes de eventos sazonais como Black Friday ou fechamento trimestral.
