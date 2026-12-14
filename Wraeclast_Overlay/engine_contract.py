"""Conservative local CLI contract check; does not certify engine semantics."""
import hashlib,json,re,math


def option_present(helptext,flag):
    return bool(re.search(r'(?<![\w-])'+re.escape(flag)+r'(?![\w-])',helptext))


def requirements(game,args):
    """Return command path and flags; never interpolate user data into help calls."""
    if game=='PoE 1':
        if not args or args[0]!='--offline':raise ValueError('CLI PoE 1 exige modo offline')
        rest=args[1:]; command=rest[:2] if rest and rest[0] in ('item','tree') else rest[:1]
        allowed={('status',),('load',),('summary',),('audit',),('item','try'),('rank-gems',),('weights',),('tree','rank-wheels'),('diagnose',),('map-regex',)}
    elif game=='PoE 2':
        if args==['--help']:return (),()
        rest=args;command=rest[:2];allowed={('pob',x) for x in ('load','stats','audit','eval-item','supports','weights','nodes','fix-gaps','spirit','runes','ablate')}
    else:raise ValueError('Jogo inválido')
    if tuple(command) not in allowed:raise ValueError('Comando não permitido')
    # Known options with values; an item text starting with -- is not an option.
    flags=[];takes_value={'--target','--slot','--file','--equip-slot','--item-text','--top','--section'};switches={'--json','--add-link'}
    i=len(command)
    while i<len(rest):
        token=rest[i];i+=1
        if token in takes_value:
            if i>=len(rest):raise ValueError('Argumento ausente')
            flags.append(token);i+=1
        elif token in switches:flags.append(token)
        elif token.startswith('-'):raise ValueError('Opção não permitida')
        elif tuple(command) not in (('load',),('pob','load')):raise ValueError('Argumento inesperado')
    return tuple(command),tuple(flags)


def preflight(game,commands,run):
    """run(args) returns stdout or raises; no build loads before all checks pass."""
    root=run(['--help']);verified={}
    if game=='PoE 1' and not option_present(root,'--offline'):raise ValueError('Contrato local não confirma --offline')
    for args in commands:
        path,flags=requirements(game,args)
        if not path:continue
        if path not in verified:verified[path]=run(list(path)+['--help'])
        # Global options may only appear in root help; action-specific ones cannot.
        for flag in flags:
            if not (option_present(verified[path],flag) or (flag in ('--json','--target') and option_present(root,flag))):
                raise ValueError('Contrato local não confirma '+ ' '.join(path)+' '+flag)
    return len(verified)


def decode(text):
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError('Chave JSON duplicada')
            out[k]=v
        return out
    def invalid(_):raise ValueError('Número JSON não finito')
    try:value=json.loads(text,object_pairs_hook=unique,parse_constant=invalid)
    except (ValueError,RecursionError) as e:raise ValueError('Resposta JSON inválida do motor') from e
    if not isinstance(value,(dict,list)) or not value:raise ValueError('Resposta JSON vazia ou incompatível')
    if isinstance(value,dict) and (value.get('error') or value.get('ok') is False or value.get('success') is False):raise ValueError('Motor retornou erro no JSON')
    # Also reject overflowing exponent literals (1e999).
    stack=[value];count=0
    while stack:
        x=stack.pop();count+=1
        if count>100000:raise ValueError('JSON excessivo')
        if isinstance(x,float) and not math.isfinite(x):raise ValueError('Número JSON não finito')
        if isinstance(x,dict):stack.extend(x.values())
        elif isinstance(x,list):stack.extend(x)
    return value


def receipt(game,action,version_ok,commands_checked,outputs):
    """Only operation metadata; never raw output, build hash, file paths or profile."""
    return {'schema':1,'game':game,'action':action,'version_command_ok':bool(version_ok),'commands_checked':commands_checked,'json_responses':len(outputs),'response_sha256':[hashlib.sha256(x.encode('utf-8')).hexdigest() for x in outputs], 'status':'contract_and_json_passed','semantic_validation':'pending','release_evidence':'requires_review'}
