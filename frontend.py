# SPDX-License-Identifier: MIT
"""UI integration recipe. Offsets refer to the unmodified, hash-checked source."""
import json

BASE = "web/src/features/system-settings/"
EDITOR = BASE + "models/channel-ratio-editor.tsx"
FIELD = "  ChannelGroupRatio: string\n"
DEFAULT = "  ChannelGroupRatio: '{}',\n"
FORM = """            <FormField
              control={form.control}
              name='ChannelGroupRatio'
              render={({ field }) => (
                <FormItem>
                  <FormLabel>{t('Channel ratios')}</FormLabel>
                  <FormControl>
                    <JsonCodeEditor value={field.value} onChange={field.onChange}
                      onBlur={field.onBlur} name={field.name} textareaRef={field.ref} />
                  </FormControl>
                  <FormDescription>
                    {t('The selected channel overrides the group ratio. Other routes keep their regular pricing.')}
                  </FormDescription>
                  <FormMessage />
                </FormItem>
              )}
            />

"""
SECTIONS = {
    "models/__tests__/group-pricing-decimals.test.tsx": (
        "c318775b5873834142616f537707415389023c7d220a668d5b76b80799a02f69",
        {41: "        channelGroupRatio='{}'\n"},
    ),
    "types.ts": ("83ced9c7d106a25694d3103835eab6abccf552f51b3520a1a70e1f79bb8e24dd",
                 {264: FIELD, 304: FIELD}),
    "models/index.tsx": ("cc8646867de74c573e48c3a46b6facaa2e8b14b9cb1d20439b4626df3bc35071",
                         {62: DEFAULT}),
    "billing/index.tsx": ("765b662705355f000ff91d75722e45ff28030122fa2cce582f3f09d8820c8fee",
                          {58: DEFAULT}),
    "billing/section-registry.tsx": ("7607b2a12e8791416475505563aaae8a51d1128ea727c4d83a6bb9ed5c97f18e",
                                    {48: "  ChannelGroupRatio: settings.ChannelGroupRatio,\n"}),
    "models/ratio-settings-card.tsx": (
        "22a45f8048e9ef7fa94bad1095a6311ea8157237a45bdab660477266902936b7",
        {
            19: "import { validChannelRates } from './channel-ratio-editor'\n",
            139: "    ChannelGroupRatio: createJsonStringField(t, {\n"
                 "      predicate: validChannelRates,\n"
                 "      predicateMessage: 'Invalid channel pricing rules',\n    }),\n",
            250: "    ChannelGroupRatio: normalizeJsonString(groupDefaults.ChannelGroupRatio),\n",
            290: "      ChannelGroupRatio: formatJsonForTextarea(groupDefaults.ChannelGroupRatio),\n",
            340: "      ChannelGroupRatio: normalizeJsonString(groupDefaults.ChannelGroupRatio),\n",
            354: "      ChannelGroupRatio: formatJsonForTextarea(groupDefaults.ChannelGroupRatio),\n",
            418: "        ChannelGroupRatio: normalizeJsonString(values.ChannelGroupRatio),\n",
        },
    ),
    "models/group-ratio-visual-editor.tsx": (
        "0ddcdae847cc0ecc534be08d9807001dd78f26037141f0cee2a0e6a203ad28ad",
        {
            86: "import { ChannelRatioEditor } from './channel-ratio-editor'\n",
            90: "  | 'channels'\n",
            101: "  channelGroupRatio: string\n",
            276: "  channelGroupRatio,\n",
            359: "          <TabsTrigger value='channels' className='px-3'>\n"
                 "            {t('Channel ratios')}\n          </TabsTrigger>\n",
            383: """      <TabsContent value='channels'>
        {section === 'channels' && (
          <ChannelRatioEditor
            value={channelGroupRatio}
            groups={registryNames}
            onChange={(value) => onChange('ChannelGroupRatio', value)}
          />
        )}
      </TabsContent>
""",
        },
    ),
    "models/group-ratio-form.tsx": (
        "6aff78aae3fc81f7dc5b6529b027b5b9218fe82eb417dea17cd2b588f455738b",
        {72: FIELD, 173: "            channelGroupRatio={values.ChannelGroupRatio ?? '{}'}\n", 338: FORM},
    ),
    "models/__tests__/group-settings.test.tsx": (
        "ca8d43c35a1d93160531b5d566788071e129ebd2a28a641b8f5823bcee2c57de",
        {41: DEFAULT, 52: "  ChannelGroupRatio: z.string(),\n"},
    ),
}
HOOKS = {BASE + name: spec for name, spec in SECTIONS.items()}
HOOKS["web/src/features/about/index.tsx"] = (
    "f695ef36277360c199e3277f2ff3af82cd2078ea51f98f048b817fdd1ced38ec",
    {30: """function ProjectSource() {
  const { t } = useTranslation()
  return (
    <div className='mx-auto flex max-w-6xl justify-end px-4 pt-4 text-sm'>
      <a className='text-primary underline underline-offset-4' href='/new-api-channel-source.tar.gz' download>
        {t('Full source')}
      </a>
    </div>
  )
}

""",
     143: "        <ProjectSource />\n",
     151: "        <ProjectSource />\n",
     164: "        <ProjectSource />\n",
     176: "      <ProjectSource />\n"},
)

LOCALES = {
    "en": "9cd88037682289ea5331b995553b680eed7414675377175e28dd0a0ef8d1157c",
    "zh": "60a8b3a4f661736def9fd357fd2a4b21c5716247778db9468ae7914e63c7a81d",
    "zh-TW": "085004106b4e5927748eb2c80b2c64c15f53bb7f5b123091a4b84b1d5ff5a19d",
    "fr": "eabe96b7ffae1a444ae5ab89599c65e6284a796f3fd94993b6734c867cecbe81",
    "ja": "eb35471a8c22de47da3b4242522af33530ebc66975cb5e6e3099611bcd78b94b",
    "ru": "6fe7807e27e96c655905481db283f6b902a88baddfa3bde7eda82efd15e6c323",
    "vi": "381e5d72a27c2a77c1c9a7735957d928f3e59cf269b3dc598b2abce6ca5c915f",
}
LABELS = [
    ["Channel ratios", "渠道倍率", "渠道倍率", "Multiplicateurs par canal", "チャネル倍率", "Коэффициенты каналов", "Hệ số kênh"],
    ["Invalid channel pricing rules", "渠道倍率规则无效", "渠道倍率規則無效", "Règles tarifaires invalides", "チャネル倍率の設定が無効です", "Некорректные правила тарификации", "Quy tắc tính phí kênh không hợp lệ"],
    ["The selected channel overrides the group ratio. Other routes keep their regular pricing.",
     "匹配分组和渠道时，直接使用这里的倍率。其他请求仍按原规则计费。",
     "符合分組和渠道時，直接使用此處的倍率。其他請求仍按原規則計費。",
     "Ce canal remplace le multiplicateur du groupe. Les autres routes gardent leurs tarifs.",
     "一致するグループとチャネルにこの倍率を適用します。その他の料金は変わりません。",
     "Коэффициент канала заменяет коэффициент группы. Для других маршрутов тарифы не меняются.",
     "Khi khớp nhóm và kênh, hệ số này thay thế hệ số nhóm. Các tuyến khác giữ giá cũ."],
    ["No channel overrides. Group pricing applies.", "尚未设置渠道倍率，沿用分组计费。", "尚未設定渠道倍率，沿用分組計費。", "Aucune règle. Le tarif du groupe s’applique.", "未設定のためグループ料金が適用されます。", "Нет правил. Применяется тариф группы.", "Chưa có quy tắc. Áp dụng phí theo nhóm."],
    ["Save group settings to activate changes.", "点击「保存分组设置」后生效。", "按「儲存分組設定」後生效。", "Enregistrez les paramètres du groupe pour appliquer les modifications.", "グループ設定を保存して変更を適用してください。", "Сохраните настройки группы для применения изменений.", "Lưu cài đặt nhóm để áp dụng thay đổi."],
    ["This channel already has a ratio in this group.", "该分组已为此渠道设置倍率。", "此分組已為該渠道設定倍率。", "Ce canal a déjà un multiplicateur dans ce groupe.", "このグループで既に設定されているチャネルです。", "Для этого канала уже задан коэффициент в группе.", "Kênh này đã có hệ số trong nhóm."],
]
for index, (lang, digest) in enumerate(LOCALES.items()):
    additions = "".join(
        f"    {json.dumps(row[0])}: {json.dumps(row[index], ensure_ascii=False)},\n"
        for row in LABELS
    )
    HOOKS[f"web/src/i18n/locales/{lang}.json"] = (digest, {2: additions})
