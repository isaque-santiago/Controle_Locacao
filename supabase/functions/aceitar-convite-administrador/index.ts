// Edge Function: aceita um convite de administrador (Dono ou Financeiro) e cria o acesso — tela
// de Ajuda não; ver Arquivos/Referencia_Tecnica.md, "Convites de administrador".
//
// Por que existe: criar um usuário no Supabase Auth exige a chave service_role, que NUNCA pode ir
// para o app nem para o repositório. Quem aceita o convite ainda não tem conta (às vezes nem existe
// ainda), então não há sessão nem RLS que valham — só o código do convite garante quem pode usar
// esta função. Ela roda dentro do Supabase, onde a service_role é um segredo injetado
// automaticamente (SUPABASE_SERVICE_ROLE_KEY) e nunca sai de lá.
//
// Segurança: sem Authorization. O código (8 caracteres, migration
// `20261207150000_convites_administrador.sql`) precisa existir, não ter sido usado nem cancelado e
// não ter passado das 48 horas; depois de usado, nunca mais vale (sqrt de uso único).
//
// Corpo (POST, JSON): { "codigo": "Y36M-JC4M", "nome": "...", "email": "...", "senha": "..." }
// Resposta: sempre JSON. { ok: true } ou { ok: false, erro: "mensagem" }.
//
// Publicar (uma vez por projeto Supabase, dev e produção):
//   supabase functions deploy aceitar-convite-administrador --project-ref <ref-do-projeto>

import { createClient } from "npm:@supabase/supabase-js@2";

// As regras abaixo devem ser iguais às de src/domain/convites_administrador.py.
const TAMANHO_CODIGO = 8;
const TAMANHO_MINIMO_SENHA = 8;
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

const CABECALHOS = {
  "Content-Type": "application/json",
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
};

function responder(corpo: Record<string, unknown>, status = 200): Response {
  return new Response(JSON.stringify(corpo), { status, headers: CABECALHOS });
}

function normalizarCodigo(valor: string): string {
  return (valor ?? "").toUpperCase().replace(/[^A-Z0-9]/g, "");
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CABECALHOS });
  if (req.method !== "POST") return responder({ ok: false, erro: "Método não permitido." }, 405);

  let corpo: { codigo?: string; nome?: string; email?: string; senha?: string };
  try {
    corpo = await req.json();
  } catch {
    return responder({ ok: false, erro: "Requisição inválida." }, 400);
  }

  const codigo = normalizarCodigo(corpo.codigo ?? "");
  const nome = (corpo.nome ?? "").trim();
  const email = (corpo.email ?? "").trim().toLowerCase();
  const senha = corpo.senha ?? "";

  if (codigo.length !== TAMANHO_CODIGO) return responder({ ok: false, erro: "Código inválido." }, 400);
  if (!nome) return responder({ ok: false, erro: "Informe seu nome." }, 400);
  if (!EMAIL_RE.test(email)) return responder({ ok: false, erro: "Informe um e-mail válido." }, 400);
  if (senha.length < TAMANHO_MINIMO_SENHA) {
    return responder({ ok: false, erro: `A senha precisa ter pelo menos ${TAMANHO_MINIMO_SENHA} caracteres.` }, 400);
  }

  const url = Deno.env.get("SUPABASE_URL")!;
  const serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
  const admin = createClient(url, serviceKey, { auth: { persistSession: false, autoRefreshToken: false } });

  const { data: convite, error: erroConvite } = await admin
    .from("convites_administrador")
    .select("id, papel, usado_em, cancelado_em, expira_em")
    .eq("codigo", codigo)
    .maybeSingle();
  if (erroConvite) return responder({ ok: false, erro: "Não foi possível conferir o código." }, 500);
  if (!convite) return responder({ ok: false, erro: "Código inválido." }, 400);
  if (convite.cancelado_em) return responder({ ok: false, erro: "Este código foi cancelado." }, 400);
  if (convite.usado_em) return responder({ ok: false, erro: "Este código já foi usado." }, 400);
  if (new Date(convite.expira_em).getTime() <= Date.now()) {
    return responder({ ok: false, erro: "Este código expirou. Peça um novo convite." }, 400);
  }

  const criado = await admin.auth.admin.createUser({ email, password: senha, email_confirm: true });
  const usuarioId = criado.data?.user?.id;
  if (!usuarioId) {
    const mensagem = (criado.error?.message ?? "").toLowerCase().includes("already")
      ? "Este e-mail já está em uso."
      : "Não foi possível criar o usuário.";
    return responder({ ok: false, erro: mensagem });
  }

  const { error: erroAdmin } = await admin
    .from("administradores")
    .insert({ user_id: usuarioId, nome, papel: convite.papel });
  if (erroAdmin) {
    await admin.auth.admin.deleteUser(usuarioId); // não deixa usuário sem acesso nenhum
    return responder({ ok: false, erro: "Não foi possível conceder o acesso." });
  }

  // Marca o convite como usado só agora que o acesso já existe; se outra chamada ganhou a corrida
  // (código usado duas vezes ao mesmo tempo), desfaz o que acabou de criar.
  const { data: marcado, error: erroMarcar } = await admin
    .from("convites_administrador")
    .update({ usado_em: new Date().toISOString(), usado_por: usuarioId })
    .eq("id", convite.id)
    .is("usado_em", null)
    .select("id")
    .maybeSingle();
  if (erroMarcar || !marcado) {
    await admin.from("administradores").delete().eq("user_id", usuarioId);
    await admin.auth.admin.deleteUser(usuarioId);
    return responder({ ok: false, erro: "Este código já foi usado." }, 400);
  }

  return responder({ ok: true });
});
