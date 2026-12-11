// TEMPORARY proof driver for #168081 / #168070 — never merges.
// Drives the REAL updater stagers (bundled from this checkout) against an EFS-encrypted
// source, with os.tmpdir() pointed at whatever TEMP the step chose.
import { type ChildProcess, spawn } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

import { stageMsixPackage } from '../../apps/desktop/electron/updater/msix-stage'
import { startRelaunchWaiter } from '../../apps/desktop/electron/updater/relaunch-waiter'

const [leg, stageSrc, waiterSrc, descriptorFile] = process.argv.slice(2)
const FEED_URL = 'https://updates.example/releases/win32/canary/canary.appinstaller'
const ENTRY = {
  kind: 'MainBundle',
  name: 'NousResearch.HermesBundledCanary',
  publisher: 'CN=Nous Research, O=Nous Research',
  version: '26.1201.2.4413',
  uri: 'https://updates.example/releases/win32/canary/HermesBundled-26.1201.2.4413-win.msixbundle'
}

function err(e: unknown): Record<string, unknown> {
  const x = e as NodeJS.ErrnoException
  return { code: x?.code, errno: x?.errno, message: String(x?.message ?? e) }
}

async function main(): Promise<void> {
  const out: Record<string, unknown> = { leg, tmpdir: os.tmpdir() }

  // 1. Raw control: the primitive main used.
  try {
    await fs.promises.copyFile(stageSrc, path.join(os.tmpdir(), `raw-${leg}.ps1`))
    out.rawCopyFile = { ok: true }
  } catch (e) {
    out.rawCopyFile = { ok: false, ...err(e) }
  }

  // 2. The real stageMsixPackage (descriptor read + PowerShell child faked; the copy is real).
  let stagedBytesEqual: boolean | null = null
  try {
    const r = await stageMsixPackage(
      { descriptorFile, descriptorUrl: FEED_URL, identityName: ENTRY.name, scriptPath: stageSrc },
      {
        command: async () => ({ stdout: JSON.stringify(ENTRY), stderr: '' }),
        spawn: (_c, args, opts): ChildProcess => {
          const staged = args[args.indexOf('-File') + 1]
          stagedBytesEqual = fs.readFileSync(staged).equals(fs.readFileSync(stageSrc))
          return spawn(
            process.execPath,
            ['-e', `console.log(JSON.stringify({event:'done',ok:true,stagedFullName:'NousResearch.HermesBundledCanary_26.1201.2.4413_x64__e60prshbsznhj',version:'26.1201.2.4413'}))`],
            opts
          )
        }
      }
    )
    out.stageMsix = { ok: true, stagedBytesEqual, version: r.version }
  } catch (e) {
    out.stageMsix = { ok: false, stagedBytesEqual, ...err(e) }
  }

  // 3. The real startRelaunchWaiter (child faked to exit; the copy is real).
  const logs: string[] = []
  let waiterSpawned = false
  let waiterBytesEqual: boolean | null = null
  await startRelaunchWaiter(
    { processId: process.pid, processStartTimeMs: 1_000_000, identityName: 'efs-proof', scriptPath: waiterSrc },
    {
      pollMs: 20,
      log: (m: string) => void logs.push(m),
      spawn: (_c, args, opts): ChildProcess => {
        waiterSpawned = true
        const staged = args[args.indexOf('-File') + 1]
        waiterBytesEqual = fs.readFileSync(staged).equals(fs.readFileSync(waiterSrc))
        return spawn(process.execPath, ['-e', 'process.exit(2)'], { ...opts, stdio: 'ignore' })
      }
    } as never
  )
  out.relaunchWaiter = {
    copied: waiterSpawned,
    waiterBytesEqual,
    copyError: logs.find(l => l.includes('cannot copy')) ?? null
  }

  console.log(`RESULT ${JSON.stringify(out)}`)
}

main().catch(e => {
  console.log(`RESULT ${JSON.stringify({ leg, driverCrash: err(e) })}`)
  process.exitCode = 3
})
