# skills

Guillaume's agent skills, in the collection layout that
[`anthropics/skills`](https://github.com/anthropics/skills) uses:

```text
skills/<skill-name>/SKILL.md
```

[agent-skills-cli](https://www.npmjs.com/package/agent-skills-cli) treats every
directory holding a `SKILL.md` (up to 3 levels below the root) as a skill; the
`-s`/`@skill` selectors match the **directory name**.

## Install one skill

```sh
npx -y agent-skills-cli add https://github.com/gmarceau/skills -s common-conventions -a amp -y
```

## Install through agent-profile

Add one line to a profile in
[`gmarceau/dotfiles` `agent-profile/profiles/`](https://github.com/gmarceau/dotfiles/tree/main/agent-profile/profiles):

```text
gmarceau/skills@common-conventions
```
