---
trigger: always_on
description: "Seguridad Git en Pixel Forge AI: prohibido reset --hard, clean, push, borrar ramas o commits, y no mezclar versiones posteriores sin autorización."
---

# Git: protección del trabajo existente

**Prohibido sin autorización explícita del usuario:**

- `git reset --hard`, `git clean`, `git checkout -- <archivo>` para descartar
  cambios sin commit.
- `git push` (ninguna rama, ningún tag).
- Eliminar ramas, tags o commits; reescribir historia.
- Sobrescribir `master` o descartar sus commits (contiene trabajo 0.5 sin
  subir).
- Merge o cherry-pick de cambios de 0.3, 0.4 o 0.5 sobre `recovery/0.2`.

**Antes de cambiar de rama o de base:**

1. `git status` — confirmar árbol limpio o preservar primero los cambios sin
   commit en un commit o stash propio.
2. Preservar el HEAD actual en una rama de respaldo independiente.
3. Verificar después con `git rev-parse HEAD` y `git diff` que el árbol
   corresponde al commit esperado.

**Respaldos que no deben tocarse ni eliminarse:**

- `backup/beta-2026-12-07` y `master` → `204bd96` (0.5, 9 commits sin subir).
- `backup/pre-0.2-recovery-2026-12-07` y `recovery/0.4-stable` → `e1c7f93` (0.4).
- Stash `stash@{0}: backup-beta-before-0.4-recovery`.

La rama de trabajo es `recovery/0.2` sobre el commit
`dc02f6e9548d4b79604c0b4cf61d03e22eac0d19`. Cualquier desviación debe
reportarse al usuario antes de continuar.
