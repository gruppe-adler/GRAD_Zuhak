"""The game's MatPBRMulti and MatPBRBasic as Blender materials: build(material, path of the .emat). MatPBRMulti is mixed the way the game's shader does it (read from ps_pbrfull$GBUFFER$PBRMULTIDET):
  layer n   = saturate((mask map x scale + offset) (S + 1) - S + S x detail mask)          S = MaskSharpness; R, G, B of the mask map = layers 2, 3, 4
  MCR       = overlay on the colour (0.5 = as it is), alpha on the roughness;   the vertex colour multiplies
  dirt      = saturate(((S + 1) VFX.r - S + S x mask) x opacity);   mud = saturate(12.75 (opacity - 1 + VFX.g x mask))
ROOTS = folders to look in, first match wins, textures as .tif or .png; UV = names of the mesh's two UV maps; TINT = name of its colour attribute"""
import bpy, os, re
ROOTS, UV, TINT = [], ['U0', 'U1'], None


def res(p):
    p = re.sub(r'^\{\w+\}', '', p)
    for r in ROOTS:
        for q in ([p[:-5] + e for e in ('.tif', '.png')] if p.endswith('.edds') else [p]):
            if os.path.exists(os.path.join(r, q)): return os.path.join(r, q)
    print('MISSING', p)


def parse(f):
    tk = re.findall(r'"[^"]*"|[{}]|[^\s{}"]+|\n', open(f, encoding='utf-8').read()); st = [{}]; line = []
    for t in tk + ['\n']:
        if t == '{': d = {'_h': line}; st[-1][line[0] if line else '_'] = d; st.append(d); line = []
        elif t in ('}', '\n'):
            if line: st[-1][line[0]] = [v.strip('"') for v in line[1:]]; line = []
            if t == '}': st.pop()
        else: line.append(t)
    return st[0]


def build(m, f):
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; L = nt.links.new; out = N('ShaderNodeOutputMaterial'); bs = N('ShaderNodeBsdfPrincipled'); L(bs.outputs[0], out.inputs[0]); r = parse(f); kind = next(iter(r)); r = r[kind]; g = lambda k, d=1.0: float(r[k][0]) if k in r and len(r[k]) else d

    def put(sock, v):
        if isinstance(v, (int, float, tuple)): sock.default_value = v
        else: L(v, sock)

    def M(op, x, y=0.0, clamp=False): n = N('ShaderNodeMath'); n.operation = op; n.use_clamp = clamp; put(n.inputs[0], x); put(n.inputs[1], y); return n.outputs[0]

    def mix(w, a, b, mode='MIX', clamp=False): n = N('ShaderNodeMix'); n.data_type = 'RGBA'; n.blend_type = mode; n.clamp_result = clamp; put(n.inputs[0], w); put(n.inputs[6], a); put(n.inputs[7], b); return n.outputs[2]

    def sep(c): n = N('ShaderNodeSeparateColor'); L(c, n.inputs[0]); return n.outputs

    def tex(k, cs, uvk=None, ch=0, extra=1.0):
        t = r.get(uvk) if uvk else None; T = [float(t.get(q, [d])[0]) for q, d in (('TilingU', 1), ('TilingV', 1), ('OffsetU', 0), ('OffsetV', 0))] if t else [1, 1, 0, 0]; q = N('ShaderNodeTexImage'); p = res(r[k][0]) if k in r else None
        if p is None: return None
        q.image = bpy.data.images.load(p, check_existing=True); q.image.colorspace_settings.name = cs; q.image.alpha_mode = 'CHANNEL_PACKED'; u = N('ShaderNodeUVMap'); u.uv_map = UV[min(ch, len(UV) - 1)]; mp = N('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (T[0] * extra, T[1] * extra, 1); mp.inputs['Location'].default_value = (T[2] * extra, -T[3] * extra, 0); L(u.outputs[0], mp.inputs[0]); L(mp.outputs[0], q.inputs[0]); return q
    GEO = N('ShaderNodeNewGeometry').outputs['Normal']; vm = lambda op, a, b=None: (lambda n: (setattr(n, 'operation', op), L(a, n.inputs[0]), b is not None and L(b, n.inputs[1]), n.outputs[0])[-1])(N('ShaderNodeVectorMath'))

    def nrm(t, p, ch=0):
        s = sep(t.outputs[0]); c = N('ShaderNodeCombineColor'); L(s[0], c.inputs[0]); L(M('SUBTRACT', 1.0, s[1]), c.inputs[1]); X, Y = [M('SUBTRACT', M('MULTIPLY', q, 2.0), 1.0) for q in (s[0], M('SUBTRACT', 1.0, s[1]))]; L(M('ADD', 0.5, M('MULTIPLY', 0.5, M('SQRT', M('SUBTRACT', 1.0, M('ADD', M('MULTIPLY', X, X), M('MULTIPLY', Y, Y)), True)))), c.inputs[2]); n = N('ShaderNodeNormalMap'); n.uv_map = UV[min(ch, len(UV) - 1)]; n.inputs['Strength'].default_value = p; L(c.outputs[0], n.inputs['Color']); return n.outputs[0]
    col = lambda k: tuple(float(v) for v in r.get(k, [1, 1, 1])[:3]) + (1.0,); two = ' '.join(r.get('UVSrcGlobalMaps', [])).endswith('2'); c1 = 1 if two else 0
    if kind != 'MatPBRMulti':
        t = tex('BCRMap', 'sRGB', 'GlobalMapsUVTransform')
        if t is None: bs.inputs['Base Color'].default_value = (0.3, 0.3, 0.3, 1); return
        c = mix(1.0, t.outputs[0], col('Color'), 'MULTIPLY'); ro = M('MULTIPLY', t.outputs[1], g('RoughnessScale'), True); q = tex('NMOMap', 'Non-Color', 'GlobalMapsUVTransform')
        if q: c = mix(0.7, c, q.outputs[1], 'MULTIPLY'); L(nrm(q, g('NormalPower')), bs.inputs['Normal'])
        if TINT: v = N('ShaderNodeVertexColor'); v.layer_name = TINT; c = mix(1.0, c, v.outputs[0], 'MULTIPLY')
        L(c, bs.inputs['Base Color']); L(ro, bs.inputs['Roughness']); return
    mk = tex('MaskMap', 'Non-Color', ch=c1); mk = sep(mk.outputs[0]) if mk else (0.0, 0.0, 0.0); cur = None
    for i in range(1, 5):
        if 'BCR_%d' % i not in r or (i > 1 and 'Enabled_%d' % i not in r): continue
        s = 'UVTransform_%d' % i; b, n = tex('BCR_%d' % i, 'sRGB', s), tex('NMO_%d' % i, 'Non-Color', s); v = [mix(1.0, b.outputs[0], col('Color_%d' % i), 'MULTIPLY'), M('MULTIPLY', b.outputs[1], g('Roughness_%d' % i), True), M('MULTIPLY', n.outputs[1], g('AO_%d' % i), True) if n else 1.0, vm('SUBTRACT', nrm(n, g('DetNormal_%d' % i)), GEO) if n else (0.0, 0.0, 0.0)]
        if cur is None: cur = v; continue
        S = g('MaskSharpness_%d' % i); d = tex('Mask_%d' % i, 'Non-Color', s, extra=g('MaskUVScale_%d' % i)); a = M('MULTIPLY', mk[i - 2], g('Mask%sScale' % ('Red', 'Green', 'Blue')[i - 2]), True); w = M('ADD', M('SUBTRACT', M('MULTIPLY', M('ADD', a, g('MaskOffset_%d' % i, 0)), S + 1), S), M('MULTIPLY', sep(d.outputs[0])[0], S) if d else S, True)
        cur = [mix(w, cur[0], v[0]), M('ADD', M('MULTIPLY', cur[1], M('SUBTRACT', 1.0, w)), M('MULTIPLY', v[1], w)), M('ADD', M('MULTIPLY', cur[2], M('SUBTRACT', 1.0, w)), M('MULTIPLY', v[2], w)) if not isinstance(cur[2], float) else v[2], mix(w, cur[3], v[3])]
    c, ro, ao, n = cur; c = mix(1.0, c, col('Color'), 'MULTIPLY') if 'Color' in r else c; q = tex('GlobalMCRMap', 'sRGB' if os.environ.get('BK_MCR') == 'srgb' else 'Non-Color', ch=c1)
    if q:                                                      # overlay with the picture's distance from 0.5
        pw = N('ShaderNodeVectorMath'); pw.operation = 'MULTIPLY_ADD'; L(q.outputs[0], pw.inputs[0]); p = g('OverlayBlackPower'); pw.inputs[1].default_value = (p,) * 3; pw.inputs[2].default_value = (0.5 - 0.5 * p,) * 3; c = mix(1.0, pw.outputs[0], c, 'HARD_LIGHT' if False else 'OVERLAY', True) if True else c; ov = q.outputs[1]; ro = M('MULTIPLY', M('MULTIPLY', ro, ov), 2.0, True)
    if TINT: v = N('ShaderNodeVertexColor'); v.layer_name = TINT; c = mix(1.0, c, v.outputs[0], 'MULTIPLY')
    vf = tex('VFXMap', 'Non-Color', ch=c1)
    if vf:
        vs = sep(vf.outputs[0])
        if g('DirtOpacity') > 0 and 'DirtBCRMap' in r: S = g('DirtLayerSharpness'); d, dm = tex('DirtBCRMap', 'sRGB', 'DirtUVTransform'), tex('DirtMaskMap', 'Non-Color', 'DirtUVTransform'); w = M('MULTIPLY', M('ADD', M('SUBTRACT', M('MULTIPLY', vs[0], S + 1), S), M('MULTIPLY', sep(dm.outputs[0])[0], S)), g('DirtOpacity'), True); c = mix(w, c, mix(1.0, d.outputs[0], col('DirtColor'), 'MULTIPLY')); ro = M('ADD', M('MULTIPLY', ro, M('SUBTRACT', 1.0, w)), M('MULTIPLY', M('MULTIPLY', d.outputs[1], g('DirtRoughness'), True), w))
        if g('MudOpacity') > 0 and 'MudBCRMap' in r: b, mm, mn = tex('MudBCRMap', 'sRGB', 'MudUVTransform'), tex('MudMaskMap', 'Non-Color', 'MudUVTransform'), tex('MudNMOMap', 'Non-Color', 'MudUVTransform'); w = M('MULTIPLY', M('ADD', M('MULTIPLY', vs[1], sep(mm.outputs[0])[0]), g('MudOpacity') - 1), 12.75, True); c = mix(w, c, mix(1.0, b.outputs[0], col('MudColor'), 'MULTIPLY')); ro = M('ADD', M('MULTIPLY', ro, M('SUBTRACT', 1.0, w)), M('MULTIPLY', M('MULTIPLY', b.outputs[1], g('MudRoughness'), True), w)); ao = M('ADD', M('MULTIPLY', ao, M('SUBTRACT', 1.0, w)), M('MULTIPLY', mn.outputs[1], w)); n = mix(w, n, vm('SUBTRACT', nrm(mn, g('MudDetNormal')), GEO))
    nn = tex('GlobalNMOMap', 'Non-Color', 'GlobalNMOUVTransform', 1 if ' '.join(r.get('UVSrcGlobNormal', [])).endswith('2') else 0); base = nrm(nn, g('NormalPower')) if nn else GEO; c = mix(0.8, c, ao, 'MULTIPLY'); L(vm('NORMALIZE', vm('ADD', base, n)), bs.inputs['Normal']); L(c, bs.inputs['Base Color']); L(ro, bs.inputs['Roughness'])
