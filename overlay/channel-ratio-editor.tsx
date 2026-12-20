// SPDX-License-Identifier: MIT
import { useQuery } from '@tanstack/react-query'
import { Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'

import { Dialog } from '@/components/dialog'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Combobox } from '@/components/ui/combobox'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { getChannels } from '@/features/channels/api'

type Rates = Record<string, Record<string, number>>
type Draft = {
  group: string
  id: string
  rate: string
  original?: [string, string]
}
type Channel = { id: number; name: string; group: string; status: number }

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null && !Array.isArray(v)
}

export function validChannelRates(value: unknown): value is Rates {
  return (
    isObject(value) &&
    Object.entries(value).every(
      ([group, rates]) =>
        group.length > 0 &&
        group.trim() === group &&
        isObject(rates) &&
        Object.entries(rates).every(
          ([id, rate]) =>
            /^[1-9]\d*$/.test(id) &&
            Number.isSafeInteger(Number(id)) &&
            typeof rate === 'number' &&
            Number.isFinite(rate) &&
            rate > 0
        )
    )
  )
}

function decode(raw: string) {
  try {
    const parsed: unknown = JSON.parse(raw || '{}')
    return validChannelRates(parsed) ? parsed : null
  } catch {
    return null
  }
}

async function loadChannels() {
  const list: Channel[] = []
  for (let page = 1; ; page++) {
    const res = await getChannels({
      p: page,
      page_size: 100,
      id_sort: true,
      tag_mode: false,
    })
    if (!res.success || !res.data) throw new Error('Channel list unavailable')
    const { items, total } = res.data
    for (const { id, name, group, status } of items) {
      list.push({ id, name, group, status })
    }
    if (!items.length || list.length >= total) return list
  }
}

type Props = {
  value: string
  groups: string[]
  onChange: (value: string) => void
}

export function ChannelRatioEditor({ value, groups, onChange }: Props) {
  const { t } = useTranslation()
  const [draft, setDraft] = useState<Draft | null>(null)
  const query = useQuery({
    queryKey: ['channel-ratio-options'],
    queryFn: loadChannels,
    staleTime: 30000,
  })
  const rules = decode(value)
  if (!rules) return <p role='alert'>{t('Invalid channel pricing rules')}</p>

  const channels = query.data ?? []
  const entries = Object.entries(rules).flatMap(([group, ids]) =>
    Object.entries(ids).map(([id, rate]) => ({ group, id, rate }))
  )
  const matches = channels.filter((ch) =>
    ch.group.split(',').some((group) => group.trim() === draft?.group)
  )
  const groupNames = Array.from(
    new Set([...groups, ...Object.keys(rules)])
  ).sort()
  const duplicate =
    draft &&
    Object.hasOwn(rules, draft.group) &&
    Object.hasOwn(rules[draft.group], draft.id) &&
    (draft.original?.[0] !== draft.group || draft.original?.[1] !== draft.id)
  const canApply =
    draft &&
    draft.group &&
    matches.some((ch) => String(ch.id) === draft.id) &&
    !duplicate &&
    Number.isFinite(Number(draft.rate)) &&
    Number(draft.rate) > 0

  function change(original?: [string, string], edit?: Draft) {
    if (!rules) return
    // Use a Map so group names such as "constructor" remain ordinary data.
    const next = new Map(Object.entries(rules))
    if (original) {
      const [group, id] = original
      const ids = { ...next.get(group) }
      delete ids[id]
      if (Object.keys(ids).length) next.set(group, ids)
      else next.delete(group)
    }
    if (edit)
      next.set(edit.group, {
        ...next.get(edit.group),
        [edit.id]: Number(edit.rate),
      })
    onChange(JSON.stringify(Object.fromEntries(next), null, 2))
    setDraft(null)
  }

  return (
    <Card>
      <CardHeader>
        <div className='flex flex-wrap items-center justify-between gap-3'>
          <CardTitle>{t('Channel ratios')}</CardTitle>
          <Button
            type='button'
            size='sm'
            disabled={!query.isSuccess}
            onClick={() => setDraft({ group: '', id: '', rate: '' })}
          >
            <Plus className='size-4' />
            {t('Add rule')}
          </Button>
        </div>
        <CardDescription>
          {t(
            'The selected channel overrides the group ratio. Other routes keep their regular pricing.'
          )}
        </CardDescription>
      </CardHeader>
      <CardContent className='space-y-4'>
        {query.isError && (
          <Button
            type='button'
            variant='outline'
            onClick={() => void query.refetch()}
          >
            {t('Retry')}
          </Button>
        )}
        {!entries.length ? (
          <div className='text-muted-foreground rounded-lg border border-dashed px-4 py-9 text-center text-sm'>
            {query.isPending
              ? t('Loading...')
              : t('No channel overrides. Group pricing applies.')}
          </div>
        ) : (
          <div className='divide-y rounded-lg border'>
            {entries.map(({ group, id, rate }) => {
              const channel = channels.find((ch) => String(ch.id) === id)
              return (
                <div
                  className='grid grid-cols-[1fr_auto_auto] items-center gap-3 p-3 md:grid-cols-[1fr_2fr_1fr_auto]'
                  key={JSON.stringify([group, id])}
                >
                  <span className='col-span-3 truncate font-medium md:col-span-1'>
                    {group}
                  </span>
                  <span className='truncate text-sm'>
                    <span className='text-muted-foreground'>#{id} </span>
                    {channel?.name}
                    {query.isSuccess &&
                      (!channel || channel.status !== 1) &&
                      ' · ' + t('Disabled')}
                  </span>
                  <strong className='tabular-nums'>{rate}×</strong>
                  <div className='flex gap-1'>
                    <Button
                      type='button'
                      size='icon-sm'
                      variant='ghost'
                      aria-label={t('Edit') + ' ' + group + ' #' + id}
                      onClick={() =>
                        setDraft({
                          group,
                          id,
                          rate: String(rate),
                          original: [group, id],
                        })
                      }
                    >
                      <Pencil className='size-4' />
                    </Button>
                    <Button
                      type='button'
                      size='icon-sm'
                      variant='ghost'
                      aria-label={t('Remove') + ' ' + group + ' #' + id}
                      onClick={() => change([group, id])}
                    >
                      <Trash2 className='text-destructive size-4' />
                    </Button>
                  </div>
                </div>
              )
            })}
          </div>
        )}
        <p className='text-muted-foreground text-xs'>
          {t('Save group settings to activate changes.')}
        </p>
      </CardContent>
      {draft && (
        <Dialog
          open
          onOpenChange={(open) => {
            if (!open) setDraft(null)
          }}
          title={
            draft.original ? t('Edit ratio override') : t('Add ratio override')
          }
          description={t(
            'The selected channel overrides the group ratio. Other routes keep their regular pricing.'
          )}
          contentHeight='auto'
          bodyClassName='space-y-4'
          footer={
            <>
              <Button
                type='button'
                variant='outline'
                onClick={() => setDraft(null)}
              >
                {t('Cancel')}
              </Button>
              <Button
                type='button'
                disabled={!canApply}
                onClick={() => change(draft.original, draft)}
              >
                {t('Apply')}
              </Button>
            </>
          }
        >
          <div className='grid gap-2'>
            <Label htmlFor='rate-group'>{t('Group')}</Label>
            <Combobox
              id='rate-group'
              value={draft.group || null}
              options={groupNames.map((g) => ({ value: g, label: g }))}
              placeholder={t('Select a group')}
              onValueChange={(group) =>
                setDraft({ ...draft, group: group ?? '', id: '' })
              }
            />
          </div>
          <div className='grid gap-2'>
            <Label htmlFor='rate-channel'>{t('Channel')}</Label>
            <Combobox
              id='rate-channel'
              value={draft.id || null}
              disabled={!draft.group}
              options={matches.map((ch) => ({
                value: String(ch.id),
                label:
                  '#' +
                  ch.id +
                  ' ' +
                  ch.name +
                  (ch.status === 1 ? '' : ' · ' + t('Disabled')),
              }))}
              placeholder={t('Channel')}
              emptyText={t('No channels found')}
              onValueChange={(id) => setDraft({ ...draft, id: id ?? '' })}
            />
            {duplicate && (
              <p role='alert' className='text-destructive text-sm'>
                {t('This channel already has a ratio in this group.')}
              </p>
            )}
          </div>
          <div className='grid gap-2'>
            <Label htmlFor='rate-value'>{t('Ratio')}</Label>
            <Input
              type='number'
              min='0'
              step='any'
              id='rate-value'
              inputMode='decimal'
              placeholder='0.13'
              value={draft.rate}
              onChange={(event) =>
                setDraft({ ...draft, rate: event.target.value })
              }
            />
          </div>
        </Dialog>
      )}
    </Card>
  )
}
