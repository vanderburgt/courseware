/**
 * courseware: ask the participant before pi changes something.
 *
 * pi runs every tool call without asking. Claude Code asks before each command that
 * changes something, and the course relies on that: the participant stays in control and
 * sees what happens on their server. This extension gives pi the same habit.
 *
 *   - Commands that only read (ls, cat, grep, git status, coolify-api GET, ...) run at once.
 *   - Every other command is shown first: Ja / Ja, niet meer vragen / Nee.
 *     "Niet meer vragen" holds for commands that start the same way, until pi is restarted.
 *     It is never offered for sudo, rm and commands that touch secrets.
 *   - Writing a file inside the folder pi was started in runs at once; outside it, pi asks.
 *   - Reading the Coolify token file is refused: `coolify-api` reads it by itself.
 *
 * Without a screen to ask on (pi -p, JSON mode) there is nobody to ask: commands run, except
 * with COURSEWARE_PI_GATE=block, which refuses what would have been asked (used by the tests).
 *
 * `courseware install` links this file into ~/.pi/agent/extensions/. It is a habit, not a
 * security boundary: see docs/security.md of pi.
 */
import { homedir } from "node:os";
import { isAbsolute, relative, resolve } from "node:path";

/** Programs that only read, whatever their arguments. */
const READERS = new Set([
	"ls", "cat", "head", "tail", "wc", "pwd", "echo", "printf", "date", "whoami", "id", "hostname", "uname",
	"which", "type", "file", "stat", "du", "df", "free", "uptime", "tree", "grep", "rg", "jq",
	"cut", "tr", "diff", "cmp", "basename", "dirname", "realpath", "readlink", "nl", "column", "true", "test", "[",
	"cd", "getent", "nproc", "server-status", "sleep",
]);

/** Programs that only read with these first arguments. */
const READ_SUBCOMMANDS: Record<string, RegExp> = {
	git: /^(status\b|log\b|diff\b|show\b|branch\s*$|branch\s+(-a|-r|-v|-vv|--show-current|--list)\b|remote(\s+-v)?\s*$|rev-parse\b|ls-files\b|describe\b|blame\b|shortlog\b|config\s+(--get|--list|-l)\b|stash\s+list\b)/,
	gh: /^(auth\s+status|api\s+user\b(?!.*(-X|--method|-f|-F|--field|--input))|repo\s+view|repo\s+list|run\s+(list|view)|pr\s+(list|view|status|checks)|issue\s+(list|view))/,
	"coolify-api": /^(check|GET|wait|deploy-log|help)\b/,
	courseware: /^(status|list)\b/,
	docker: /^(ps|images|logs|inspect|version|info|stats\s+--no-stream)\b/,
	systemctl: /^(status|is-active|is-enabled|list-units|show)\b/,
	node: /^(--version|-v)\s*$/,
	npm: /^(--version|-v|ls|list|view|outdated)\b/,
	python3: /^(--version|-V)\s*$/,
	uv: /^(--version|pip\s+list)\b/,
	find: /^(?!(.*\s)?-(delete|exec|execdir|ok|okdir|fprint|fprintf|fls)\b)/,
	sed: /^-n\s(?!(.*\s)?(-i|--in-place))/,
	sort: /^(?!(.*\s)?(-o|--output))/,
	curl: /^-s\s+http:\/\/169\.254\.169\.254\/hetzner\/v1\/metadata\/[a-z0-9/-]+\s*$/,
};

/** Never offered "niet meer vragen". */
const ALWAYS_ASK = /^(sudo|rm|dd|mkfs|shred|chmod|chown|kill|pkill|reboot|shutdown|ufw|iptables|ip6tables|ssh|scp|rsync)\b/;
/** The Coolify token and admin login, and other files with secrets. */
const SECRETS = /(\.config\/coolify\/env|coolify-admin|\.ssh\/id_|\.pi\/agent\/auth\.json|\.claude\/\.credentials)/;

export type Decision =
	| { action: "allow" }
	| { action: "refuse"; reason: string }
	| { action: "ask"; what: string; why: string; remember?: string };

/** Split a shell command into its simple commands. Returns null when it is too clever to judge. */
export function simpleCommands(command: string): string[] | null {
	// Substitutions, redirects to files, background jobs and here-documents: ask.
	if (/\$\(|`|<<|>\s*(?!&|\/dev\/null)|>>|(^|[^&])&\s*$|\beval\b|\bexec\b|\bxargs\b/.test(command.replace(/2>&1/g, "").replace(/[12]?>\s*\/dev\/null/g, ""))) {
		return null;
	}
	return command
		.replace(/2>&1/g, "")
		.replace(/[12]?>\s*\/dev\/null/g, "")
		.split(/&&|\|\||;|\||\n/)
		.map((part) => part.trim())
		.filter(Boolean);
}

function readsOnly(simple: string): boolean {
	// Leading VAR=value assignments change nothing by themselves.
	const words = simple.replace(/^(\w+=\S*\s+)+/, "");
	const [program = "", ...rest] = words.split(/\s+/);
	const name = program.replace(/^.*\//, "");
	if (program.includes("/") && !/^(~|\$HOME)\/courseware\/(bin\/courseware|skills\/server-check\/scripts\/check\.sh)$/.test(program)) {
		return false;
	}
	if (name === "check.sh") return true;
	if (READERS.has(name)) return true;
	const sub = READ_SUBCOMMANDS[name];
	return sub ? sub.test(rest.join(" ")) : false;
}

/** The start of a command, as shown behind "niet meer vragen": the program and its subcommand. */
function prefix(command: string): string {
	const words = command.trim().split(/\s+/);
	const two = /^(git|gh|npm|uv|docker|coolify-api|courseware|systemctl|python3|node)$/.test(words[0] ?? "") && words[1] && !words[1].startsWith("-");
	return two ? `${words[0]} ${words[1]}` : (words[0] ?? "");
}

export function decide(toolName: string, input: Record<string, unknown>, cwd: string, remembered: Set<string>): Decision {
	if (toolName === "bash") {
		const command = String(input.command ?? "").trim();
		if (SECRETS.test(command) && !/^coolify-api\b/.test(command)) {
			return { action: "ask", what: command, why: "Deze opdracht raakt een bestand met een wachtwoord of sleutel." };
		}
		const parts = simpleCommands(command);
		if (parts && parts.every(readsOnly)) return { action: "allow" };
		const first = (parts ?? [command])[0] ?? command;
		const danger = (parts ?? [command]).some((p) => ALWAYS_ASK.test(p)) || !parts;
		const key = danger ? undefined : prefix(first);
		if (key && parts && parts.every((p) => readsOnly(p) || remembered.has(prefix(p)))) return { action: "allow" };
		return {
			action: "ask",
			what: command,
			why: /\bsudo\b/.test(command) ? "Deze opdracht draait als beheerder van de server (sudo)." : "Deze opdracht verandert iets.",
			remember: key,
		};
	}
	if (toolName === "read") {
		const path = String(input.path ?? "");
		if (SECRETS.test(resolve(cwd, path.replace(/^~/, homedir())))) {
			return { action: "refuse", reason: "Dit bestand bevat een wachtwoord of sleutel. Lees het niet; gebruik `coolify-api`, dat leest het zelf." };
		}
		return { action: "allow" };
	}
	if (toolName === "write" || toolName === "edit") {
		const path = resolve(cwd, String(input.path ?? "").replace(/^~/, homedir()));
		const rel = relative(cwd, path);
		const inside = rel !== "" && !rel.startsWith("..") && !isAbsolute(rel);
		if (SECRETS.test(path)) return { action: "refuse", reason: "Dit bestand bevat een wachtwoord of sleutel en wordt niet gewijzigd." };
		if (inside && !path.startsWith(resolve(homedir(), "courseware") + "/")) return { action: "allow" };
		return { action: "ask", what: `${toolName === "write" ? "Bestand schrijven" : "Bestand wijzigen"}: ${path}`, why: "Dit bestand staat buiten de map waarin je werkt." };
	}
	return { action: "allow" };
}

// biome-ignore lint/suspicious/noExplicitAny: the extension API type is only available where pi is installed
export default function (pi: any) {
	const remembered = new Set<string>();

	// biome-ignore lint/suspicious/noExplicitAny: see above
	pi.on("tool_call", async (event: any, ctx: any) => {
		const decision = decide(event.toolName, event.input ?? {}, ctx.cwd ?? process.cwd(), remembered);
		if (decision.action === "allow") return undefined;
		if (decision.action === "refuse") return { block: true, reason: decision.reason };
		if (!ctx.hasUI) {
			return process.env.COURSEWARE_PI_GATE === "block"
				? { block: true, reason: "Niet uitgevoerd: er is geen scherm om toestemming te vragen." }
				: undefined;
		}
		const yes = "Ja";
		const always = decision.remember ? `Ja, en vraag niet meer naar: ${decision.remember} …` : undefined;
		const no = "Nee";
		const choice = await ctx.ui.select(
			`${decision.why}\n\n  ${decision.what}\n\nMag dit?`,
			[yes, always, no].filter(Boolean),
		);
		if (choice === always && decision.remember) {
			remembered.add(decision.remember);
			return undefined;
		}
		if (choice === yes) return undefined;
		return { block: true, reason: "De deelnemer zei nee. Voer dit niet uit en vraag wat ze willen." };
	});
}
