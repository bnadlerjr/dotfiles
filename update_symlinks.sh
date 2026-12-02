#!/bin/bash

# Get the directory this script is stored in; assumes dotfiles to be symlinked
# are in the same directory as this file.
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

DOTFILES=( asdfrc bash_profile bashrc ctags default-gems default-npm-packages editorconfig emacs.d fzf-git.sh gemrc gitconfig gitignore_global gvimrc iex.exs lein npmrc psqlrc tmux.conf tool-versions vimrc vim )

for dotfile in "${DOTFILES[@]}"
do
    file_path=${DIR}/${dotfile}
    symlink_path=~/.${dotfile}
    echo; echo "Symlinking ${file_path} to ${symlink_path}"
    if [ -f $symlink_path ];
    then
        rm $symlink_path
        ln -s $file_path $symlink_path
        echo " ...overwrote ${symlink_path}"
    else
        echo " ...removing folder ${symlink_path}"
        rm -r $symlink_path
        ln -s $file_path $symlink_path
        echo " ...${symlink_path} re-linked"
    fi
done

echo " ...removing bin folder"
rm -r ~/bin
ln -s ${DIR}/bin ~/bin
echo " ...bin folder re-linked"

echo " ...removing ghostty folder"
rm -r ~/.config/ghostty
ln -s ${DIR}/ghostty ~/.config/ghostty
echo " ...ghostty folder re-linked"

# Only the config file is linked; ~/.config/herdr also holds herdr's sockets,
# logs, and session.json, so never rm -r the directory.
echo " ...removing ~/.config/herdr/config.toml"
mkdir -p ~/.config/herdr
rm -f ~/.config/herdr/config.toml
ln -s ${DIR}/herdr/config.toml ~/.config/herdr/config.toml
echo " ...herdr config re-linked"

# herdr-core keeps its own machine-local state beside this config file.
echo " ...removing ~/.config/herdr-core/config.toml"
mkdir -p ~/.config/herdr-core
rm -f ~/.config/herdr-core/config.toml
ln -s ${DIR}/herdr-core/config.toml ~/.config/herdr-core/config.toml
echo " ...herdr-core config re-linked"

# Keep PSC's personal defaults under version control.
echo " ...removing ~/.config/psc/config.toml"
mkdir -p ~/.config/psc
rm -f ~/.config/psc/config.toml
ln -s ${DIR}/psc/config.toml ~/.config/psc/config.toml
echo " ...psc config re-linked"

# Install managed GitHub plugins declared as "OWNER/REPO[/SUBDIR] [REF]".
# REF is optional; omitting it lets Herdr install the repository's default
# version, while a tag or commit pins the plugin to that version.
HERDR_GITHUB_PLUGINS="${DIR}/herdr/github-plugins"
if [ -f "${HERDR_GITHUB_PLUGINS}" ]; then
    while read -r plugin_source plugin_ref extra; do
        [ -n "${plugin_source}" ] || continue
        [[ "${plugin_source}" = \#* ]] && continue
        if [ -n "${extra}" ]; then
            echo " ...invalid Herdr plugin declaration: ${plugin_source} ${plugin_ref} ${extra}" >&2
            continue
        fi

        plugin_args=("${plugin_source}")
        [ -n "${plugin_ref}" ] && plugin_args+=(--ref "${plugin_ref}")
        plugin_args+=(-y)

        echo " ...installing Herdr plugin ${plugin_source}${plugin_ref:+ at ${plugin_ref}}"
        if herdr plugin install "${plugin_args[@]}" >/dev/null; then
            echo " ...Herdr plugin installed"
        else
            echo " ...failed to install Herdr plugin ${plugin_source}" >&2
        fi
    done < "${HERDR_GITHUB_PLUGINS}"
fi

# Register each plugin from the dotfiles repository as a local Herdr plugin.
# Use `plugin link` rather than symlinking Herdr's internal plugin state so
# Herdr records the plugin and continues to run it directly from this checkout.
for plugin_manifest in "${DIR}"/herdr/plugins/*/herdr-plugin.toml; do
    [ -f "${plugin_manifest}" ] || continue
    plugin_dir=$(dirname "${plugin_manifest}")
    echo " ...linking Herdr plugin ${plugin_dir}"
    if herdr plugin link "${plugin_dir}" --enabled >/dev/null; then
        echo " ...Herdr plugin linked"
    else
        echo " ...failed to link Herdr plugin ${plugin_dir}" >&2
    fi
done

echo " ...removing ~/.claude/CLAUDE.md"
rm -r ~/.claude/CLAUDE.md
ln -s ${DIR}/claude/CLAUDE-PERSONAL.md ~/.claude/CLAUDE.md
echo " ...~/.claude/CLAUDE.md re-linked"

echo " ...removing ~/.claude/settings.json"
rm -r ~/.claude/settings.json
ln -s ${DIR}/claude/settings.json ~/.claude/settings.json
echo " ...~/.claude/settings.json re-linked"

echo " ...removing ~/.config/ccstatusline/settings.json"
rm -r ~/.config/ccstatusline/settings.json
ln -s ${DIR}/claude/ccstatusline.json ~/.config/ccstatusline/settings.json
echo " ...~/.config/ccstatusline/settings.json re-linked"

echo " ...removing ~/.claude/commands"
rm -r ~/.claude/commands
ln -s ${DIR}/claude/commands ~/.claude/commands
echo " ...~/.claude/commands re-linked"

echo " ...removing ~/.claude/agents"
rm -r ~/.claude/agents
ln -s ${DIR}/claude/agents ~/.claude/agents
echo " ...~/.claude/agents re-linked"

echo " ...removing ~/.claude/skills"
rm -r ~/.claude/skills
ln -s ${DIR}/claude/skills ~/.claude/skills
echo " ...~/.claude/skills re-linked"

echo " ...removing ~/.claude/guidelines"
rm -r ~/.claude/guidelines
ln -s ${DIR}/claude/guidelines ~/.claude/guidelines
echo " ...~/.claude/guidelines re-linked"

mkdir -p ~/.pi/agent

echo " ...linking non-Plannotator skills into ~/.pi/agent/skills"
"${DIR}/bin/link-pi-skills" "${DIR}/claude/skills" "${HOME}/.pi/agent/skills"
echo " ...~/.pi/agent/skills re-linked"

echo " ...removing ~/.pi/agent/AGENTS.md"
rm -r ~/.pi/agent/AGENTS.md
ln -s ${DIR}/pi/AGENTS.md ~/.pi/agent/AGENTS.md
echo " ...~/.pi/agent/AGENTS.md re-linked"

echo " ...removing ~/.pi/agent/prompts"
rm -r ~/.pi/agent/prompts
ln -s ${DIR}/claude/commands ~/.pi/agent/prompts
echo " ...~/.pi/agent/prompts re-linked"

echo " ...removing ~/.pi/agent/settings.json"
rm -r ~/.pi/agent/settings.json
ln -s ${DIR}/pi/settings.json ~/.pi/agent/settings.json
echo " ...~/.pi/agent/settings.json re-linked"

echo " ...removing ~/.pi/agent/extensions"
rm -r ~/.pi/agent/extensions
ln -s ${DIR}/pi/extensions ~/.pi/agent/extensions
echo " ...~/.pi/agent/extensions re-linked"

echo " ...removing ~/.config/karabiner/karabiner.json"
rm -r ~/.config/karabiner/karabiner.json
ln -s ${DIR}/karabiner/karabiner.json ~/.config/karabiner/karabiner.json
echo " ...~/.config/karabiner/karabiner.json re-linked"

echo " ...removing ~/.config/gh/config.yml"
rm -r ~/.config/gh/config.yml
ln -s ${DIR}/gh-config.yml ~/.config/gh/config.yml
echo " ...~/.config/gh/config.yml re-linked"

echo " ...removing ~/.config/gh-dash/config.yml"
rm -r ~/.config/gh-dash/config.yml
ln -s ${DIR}/gh-dash-config.yml ~/.config/gh-dash/config.yml
echo " ...~/.config/gh-dash/config.yml re-linked"

ALFRED_SNIPPETS="${HOME}/Library/Application Support/Alfred/Alfred.alfredpreferences/snippets"
echo " ...removing ${ALFRED_SNIPPETS}"
rm -rf "${ALFRED_SNIPPETS}"
ln -s "${DIR}/alfred/snippets" "${ALFRED_SNIPPETS}"
echo " ...${ALFRED_SNIPPETS} re-linked"
