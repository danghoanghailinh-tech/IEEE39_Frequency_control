# -*- coding: ascii -*-
"""Python 2.7 worker for the installed PSSE33 engine. Run through run_study.py."""
from __future__ import print_function
import json
import os
import struct
import sys
import traceback
import csv

PSSBIN = r'C:\Program Files (x86)\PTI\PSSE33\PSSBIN'
PSSPY27 = r'C:\Program Files (x86)\PTI\PSSE33\PSSPY27'
os.environ['PATH'] = PSSBIN + ';' + PSSPY27 + ';' + os.environ.get('PATH', '')
sys.path.insert(0, PSSBIN)
sys.path.insert(1, PSSPY27)

def save_json(name, value):
    with open(name, 'w') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)

def main():
    info = {'python':sys.version, 'bits':8*struct.calcsize('P'), 'executable':sys.executable,
            'working_directory':os.getcwd(), 'psse_bin':PSSBIN, 'status':'starting'}
    save_json('environment.json', info)
    import psspy
    import redirect
    redirect.psse2py()
    info['psspy_file'] = psspy.__file__
    info['status'] = 'imported'
    save_json('environment.json', info)
    result = psspy.psseinit(100)
    info['psseinit_result'] = result
    info['has_strt'] = hasattr(psspy, 'strt')
    info['has_strt_2'] = hasattr(psspy, 'strt_2')
    info['status'] = 'initialized' if result == 0 else 'initialization_failed'
    save_json('environment.json', info)
    if result != 0:
        raise RuntimeError('psseinit failed: %r' % (result,))
    print('PSSE initialization succeeded.')
    scenario = sys.argv[1]
    if scenario != 'environment':
        run_simulation(psspy, scenario)

def checked(name, result):
    error = result[0] if isinstance(result, tuple) else result
    if error != 0:
        raise RuntimeError('%s returned %r' % (name, result))
    return result

class Agc(object):
    """Single-area AGC. ACE = B*(f_coi - f0) in MW; discrete PI with back-calculation
    anti-windup; the change of the total command is shared over the chosen units as
    GREF increments (IEESGO: GREF is P0 in pu on MBASE, so dGREF = dP_MW / MBASE).
    shortcut: no per-unit PMAX check, total command is limited so each unit stays far below its headroom."""
    header = ['AGC_ace_mw', 'AGC_u_mw', 'AGC_fcoi_hz']
    def __init__(self, psspy, cfg, step):
        self.psspy = psspy
        mb = dict((m['bus'], m['mbase_mva']) for m in cfg['machines'])
        h = dict((m['bus'], m['inertia_h_s']) for m in cfg['machines'])
        self.w = [mb[b] * h[b] for b in cfg['generator_buses']]
        self.f0 = cfg['nominal_frequency_hz']
        self.bias = sum(m['governor']['k1'] * m['mbase_mva'] for m in cfg['machines']) / self.f0
        total = sum(mb[b] for b in cfg['agc_buses'])
        self.units = [(b, mb[b], mb[b] / total) for b in cfg['agc_buses']]
        self.tu = cfg['agc_command_period_s']
        self.n_ace = int(round(cfg['agc_ace_period_s'] / step))
        self.n_cmd = int(round(self.tu / step))
        self.kp, self.ki = cfg['agc_kp'], cfg['agc_ki']
        self.umax, self.rate = cfg['agc_u_limit_mw'], cfg['agc_rate_mw_per_s']
        self.ace = self.u = self.integral = 0.0

    def step(self, k, values):
        """k = sample index counted from the event; values = channel readings."""
        fcoi = self.f0 * (1 + sum(w * values[4 * i + 2] for i, w in enumerate(self.w)) / sum(self.w))
        if k >= 0 and k % self.n_ace == 0:
            self.ace = self.bias * (fcoi - self.f0)
        if k > 0 and k % self.n_cmd == 0:
            e = self.ace
            raw = self.integral - self.kp * e - self.ki * self.tu * e
            u = min(max(raw, -self.umax), self.umax)
            u = min(max(u, self.u - self.rate * self.tu), self.u + self.rate * self.tu)
            self.integral = u + self.kp * e
            for bus, mbase, share in self.units:
                checked('agc gref', self.psspy.increment_gref(bus, '1', share * (u - self.u) / mbase))
            self.u = u
        return [self.ace, self.u, fcoi]

class AgcMulti(object):
    """Multi-area AGC. Per area: ACE_i = (P_tie_out - P_tie_out0) + B_i*(f_coi_i - f0), B_i = area K'_FHT;
    PI as in Agc; command shared over the area's chosen units by MBASE as GREF increments.
    shortcut: tie flow read at the first-listed bus end (line loss ignored), no per-unit PMAX check."""
    def __init__(self, psspy, cfg, step):
        self.psspy = psspy
        mb = dict((m['bus'], m['mbase_mva']) for m in cfg['machines'])
        h = dict((m['bus'], m['inertia_h_s']) for m in cfg['machines'])
        k1 = dict((m['bus'], m['governor']['k1']) for m in cfg['machines'])
        gb = cfg['generator_buses']
        self.f0 = cfg['nominal_frequency_hz']
        self.ties = cfg['agc_ties']
        self.tu = cfg['agc_command_period_s']
        self.n_ace = int(round(cfg['agc_ace_period_s'] / step))
        self.n_cmd = int(round(self.tu / step))
        self.kp, self.ki = cfg['agc_kp'], cfg['agc_ki']
        self.umax, self.rate = cfg['agc_u_limit_mw'], cfg['agc_rate_mw_per_s']
        self.areas = []
        for a in cfg['agc_areas']:
            gens = [b for b in gb if b in a['buses']]
            total = sum(mb[b] for b in a['units'])
            self.areas.append({
                'buses': a['buses'], 'idx': [(gb.index(b), mb[b] * h[b]) for b in gens],
                'bias': sum(k1[b] * mb[b] for b in gens) / self.f0,
                'units': [(b, mb[b], mb[b] / total) for b in a['units']],
                'ace': 0.0, 'u': 0.0, 'integral': 0.0, 'tie0': None})
        self.header = []
        for i in range(len(self.areas)):
            self.header += ['A%d_ace_mw' % (i + 1), 'A%d_u_mw' % (i + 1), 'A%d_f_hz' % (i + 1), 'A%d_tie_out_mw' % (i + 1)]

    def tie_out(self, area):
        total = 0.0
        for a, b in self.ties:
            if (a in area['buses']) != (b in area['buses']):
                ierr, flow = checked('brnflo', self.psspy.brnflo(a, b, '1'))
                total += flow.real if a in area['buses'] else -flow.real
        return total

    def step(self, k, values):
        out = []
        for area in self.areas:
            fcoi = self.f0 * (1 + sum(w * values[4 * i + 2] for i, w in area['idx']) / sum(w for i, w in area['idx']))
            tie = self.tie_out(area)
            if area['tie0'] is None:
                area['tie0'] = tie  # schedule = flow at the first sample, before the event
            if k >= 0 and k % self.n_ace == 0:
                area['ace'] = (tie - area['tie0']) + area['bias'] * (fcoi - self.f0)
            if k > 0 and k % self.n_cmd == 0:
                e = area['ace']
                raw = area['integral'] - self.kp * e - self.ki * self.tu * e
                u = min(max(raw, -self.umax), self.umax)
                u = min(max(u, area['u'] - self.rate * self.tu), area['u'] + self.rate * self.tu)
                area['integral'] = u + self.kp * e
                for bus, mbase, share in area['units']:
                    checked('agc gref', self.psspy.increment_gref(bus, '1', share * (u - area['u']) / mbase))
                area['u'] = u
            out += [area['ace'], area['u'], fcoi, tie]
        return out

def run_simulation(psspy, scenario):
    with open('study.json') as stream:
        cfg = json.load(stream)
    for fn, name in [(psspy.progress_output,'progress.log'),
                     (psspy.report_output,'report.log'),
                     (psspy.alert_output,'alerts.log')]:
        checked(name, fn(2,name,[0,0]))
    checked('read RAW', psspy.read(0,'IEEE39_v33.raw'))
    checked('fnsl', psspy.fnsl([0,0,0,0,0,0,99,0]))
    checked('solved', psspy.solved())
    checked('save solved', psspy.save('initial.sav'))
    for option in [1,2,3]:
        checked('conl %d'%option, psspy.conl(0,1,option,[0,0],[50.0,50.0,0.0,50.0]))
    for fn,args in [(psspy.cong,[0]),(psspy.ordr,[0]),(psspy.fact,[]),(psspy.tysl,[0])]:
        checked(fn.__name__,fn(*args))
    checked('save converted',psspy.save('converted.sav'))
    checked('dyre_new',psspy.dyre_new([1,1,1,1],'IEEE39.dyr','','',''))
    channels=[]
    for bus in cfg['generator_buses']:
        for quantity,code in [('pelec_pu_sbase',2),('pmech_pu_mbase',6),('speed_deviation_pu',7),('gref',14)]:
            label='G%d_%s'%(bus,quantity)
            checked('channel '+label,psspy.machine_array_channel([len(channels)+1,code,bus],'1',label[:32]))
            channels.append(label)
    for bus in cfg['frequency_buses']:
        label='BUS%d_df_pu'%bus
        checked(label,psspy.bus_frequency_channel([len(channels)+1,bus],label))
        channels.append(label)
    for load in cfg['loads']:
        label='LOAD%d_%s_p_pu_sbase'%(load['bus'],load['id'])
        checked(label,psspy.load_array_channel([len(channels)+1,1,load['bus']],load['id'],label[:32]))
        channels.append(label)
    i=psspy.getdefaultint(); f=psspy.getdefaultreal()
    checked('integration parameters',psspy.dynamics_solution_param_2([99,i,i,i,i,i,i,i],
        [1.0,f,cfg['integration_step_s'],0.04,f,f,f,f]))
    checked('relative angles',psspy.set_relang(1,38,'1'))
    checked('strt',psspy.strt(0,'simulation.out'))
    checked('initial condition check',psspy.okstrt())
    checked('snapshot',psspy.snap([-1,-1,-1,-1,-1],'initialized.snp'))
    for bus in cfg['generator_buses']:
        ierr,j=checked('governor available',psspy.mdlind(bus,'1','GOV','CON'))
        machine=next(m for m in cfg['machines'] if m['bus']==bus)
        machine['governor']={}
        for name,offset in [('k1',6),('pmax_pu',9),('pmin_pu',10)]:
            ierr,value=checked(name,psspy.dsrval('CON',j+offset))
            machine['governor'][name]=value
        ierr,j=checked('generator model',psspy.mdlind(bus,'1','GEN','CON'))
        ierr,machine['inertia_h_s']=checked('inertia',psspy.dsrval('CON',j+4))
    checked('run to zero',psspy.run(0,0.0,999999,1,0))
    step=cfg['sample_interval_s']
    finish={'flat':cfg['flat_duration_s'],'gref_test':cfg['flat_duration_s'],
            'agc':cfg['agc_duration_s'],'agc4':cfg['agc_duration_s']}.get(scenario,cfg['primary_duration_s'])
    event_applied=False
    event_index=int(round(cfg['event_time_s']/step))
    agc=Agc(psspy,cfg,step) if scenario=='agc' else AgcMulti(psspy,cfg,step) if scenario=='agc4' else None
    with open('samples.csv','wb') as stream:
        writer=csv.writer(stream)
        writer.writerow(['time_s']+channels+(agc.header if agc else []))
        for index in range(int(round(finish/step))+1):
            target=round(index*step,9)
            if index:
                checked('run %.4f'%target,psspy.run(0,target,999999,1,0))
            ierr,actual=psspy.dsrval('TIME',0)
            checked('simulation time',ierr)
            if abs(actual-target)>cfg['integration_step_s']*1.1:
                raise RuntimeError('Solver stopped before target time: %s versus %s'%(actual,target))
            values=[]
            for channel in range(1,len(channels)+1):
                ierr,value=psspy.chnval(channel)
                checked('read channel',ierr)
                values.append(value)
            extra=agc.step(index-event_index,values) if agc else []
            writer.writerow([actual]+values+extra)
            if scenario in ('primary','agc','agc4') and not event_applied and abs(target-cfg['event_time_s'])<step/10:
                # The original CONL converts all active constant-power load into I/Y.
                # Add a separate constant-power component to the existing load record.
                checked('increase active load',psspy.load_chng_4(cfg['load_bus'],'1',[i]*6,
                    [cfg['load_step_mw'],f,f,f,f,f]))
                event_applied=True
            elif scenario=='gref_test' and not event_applied and abs(target-cfg['event_time_s'])<step/10:
                # No load step: only add a small increment to one governor reference.
                checked('increment gref',psspy.increment_gref(cfg['gref_test_bus'],'1',cfg['gref_test_delta_pu']))
                event_applied=True
    if scenario in ('primary','gref_test','agc','agc4') and not event_applied:
        raise RuntimeError('Load event was not applied; check the time grid and duration.')
    summary={'scenario':scenario,'initialized':True,'completed':True,'final_time_s':actual,
             'event_applied':event_applied,'channel_names':channels,'config':cfg}
    save_json('simulation.json',summary)
    print('Completed %s to %.3f seconds.'%(scenario,actual))

if __name__ == '__main__':
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
