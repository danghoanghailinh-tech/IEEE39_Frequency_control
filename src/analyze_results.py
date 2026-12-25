"""Create plots and check physical consistency of the measured PSSE trajectories."""
from pathlib import Path
import csv
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results'/'final'  # separate from the trial outputs in results/
FIG=OUT/'figures'
FIG.mkdir(parents=True,exist_ok=True)
plt.rcParams.update({'font.size':10,'axes.grid':True,'grid.alpha':0.25,'figure.dpi':130})

def read(scenario):
    folder=ROOT/'results'/scenario
    launch=json.loads((folder/'launch.json').read_text())
    if launch.get('returncode')!=0:
        raise RuntimeError('Latest launch did not succeed: '+scenario)
    meta=json.loads((folder/'simulation.json').read_text())
    data=np.genfromtxt(folder/'samples.csv',delimiter=',',names=True)
    return meta['config'],data

def arrays(cfg,data):
    machines=cfg['machines']; sbase=cfg['system_base_mva']; f0=cfg['nominal_frequency_hz']
    speed=np.column_stack([data['G%d_speed_deviation_pu'%m['bus']] for m in machines])
    pe=np.column_stack([data['G%d_pelec_pu_sbase'%m['bus']]*sbase for m in machines])
    pm=np.column_stack([data['G%d_pmech_pu_mbase'%m['bus']]*m['mbase_mva'] for m in machines])
    weights=np.array([m['mbase_mva']*m['inertia_h_s'] for m in machines])
    fcoi=f0*(1+speed@weights/weights.sum())
    load=sum(data['LOAD%d_%s_p_pu_sbase'%(m['bus'],m['id'])]*sbase for m in cfg['loads'])
    return speed,pe,pm,fcoi,load

def save(fig,name):
    fig.tight_layout()
    fig.savefig(FIG/(name+'.png'),dpi=180)
    plt.close(fig)

def main():
    fc,fd=read('flat_final'); fs,fpe,fpm,ff,fl=arrays(fc,fd)
    pc,pd=read('primary_final'); ps,pe,pm,f,load=arrays(pc,pd)
    t=pd['time_s']; event=pc['event_time_s']; f0=pc['nominal_frequency_hz']
    before=(t>=5)&(t<event-0.01); tail=t>=t[-1]-20; after=t>event+0.01
    k=sum(m['governor']['k1']*m['mbase_mva']/f0 for m in pc['machines'])
    base_f=float(f[before].mean()); final_f=float(f[tail].mean()); df=final_f-base_f
    dpm=pm[tail].mean(axis=0)-pm[before].mean(axis=0)
    dpe=pe[tail].mean(axis=0)-pe[before].mean(axis=0)
    dload=float(load[tail].mean()-load[before].mean())
    observed=-float(dpm.sum())/df
    observed_electrical=-float(dpe.sum())/df
    nadir_index=np.where(after)[0][np.argmin(f[after])]
    initial_load_expected=sum(m['p_mw'] for m in fc['loads'])
    assert abs(fl[0]-initial_load_expected)<1.0, 'PLOAD units do not match SBASE conversion'
    flat_df=float(np.max(np.abs(fs))*f0)
    flat_dp=float(np.max(np.abs(fpe-fpe[0])))
    assert flat_df<0.001, 'Flat run has excessive frequency drift'
    assert flat_dp<1.0, 'Flat run has excessive electrical power drift'
    assert np.all(np.isfinite(f)), 'Non-finite trajectory'
    assert df<0 and dpm.sum()>0 and dload>0, 'Unexpected response to increased load'
    slope=float(np.polyfit(t[tail],f[tail],1)[0])
    metrics={'flat_max_rotor_frequency_deviation_hz':flat_df,'flat_max_pelec_drift_mw':flat_dp,
        'nominal_frequency_hz':f0,'load_step_component_mw':pc['load_step_mw'],
        'sample_interval_s':pc['sample_interval_s'],'integration_step_s':pc['integration_step_s'],
        'nadir_sampled_hz':float(f[nadir_index]),'nadir_sampled_time_s':float(t[nadir_index]),
        'frequency_initial_mean_hz':base_f,'frequency_final_mean_hz':final_f,'delta_frequency_hz':df,
        'tail_frequency_slope_hz_per_s':slope,'tail_frequency_range_hz':float(np.ptp(f[tail])),
        'governor_slope_theory_mw_per_hz':k,'governor_slope_measured_mw_per_hz':observed,
        'governor_slope_error_percent':abs(observed-k)/k*100,
        'electrical_slope_measured_mw_per_hz':observed_electrical,
        'electrical_slope_error_percent':abs(observed_electrical-k)/k*100,
        'simple_frequency_prediction_hz':f0-pc['load_step_mw']/k,
        'delta_total_pmech_mw':float(dpm.sum()),'delta_total_pelec_mw':float(dpe.sum()),
        'delta_actual_total_load_mw':dload,'delta_network_losses_mw':float(dpe.sum())-dload,
        'initial_load_channels_mw':float(fl[0]),'initial_load_raw_mw':initial_load_expected}
    (OUT/'metrics.json').write_text(json.dumps(metrics,indent=2),encoding='utf-8')
    comparisons=[]
    for folder in ['primary_dt004','primary_dt002','primary_dt001','primary_dt0005']:
        if not (ROOT/'results'/folder/'simulation.json').exists():continue
        cc,dd=read(folder);_,_,_,cf,_=arrays(cc,dd)
        comparisons.append({'step_s':cc['integration_step_s'],'nadir_sampled_hz':float(cf.min()),
            'final_mean_hz':float(cf[dd['time_s']>100].mean()),
            'tail_range_hz':float(np.ptp(cf[dd['time_s']>100]))})
    (OUT/'step_size_comparison.json').write_text(json.dumps(comparisons,indent=2),encoding='utf-8')
    fig,ax=plt.subplots(2,1,figsize=(10,6),sharex=True)
    ax[0].plot(fd['time_s'],(ff-f0)*1000);ax[0].set_ylabel('COI deviation (mHz)')
    ax[0].set_title('IEEE39: no-disturbance validation')
    for i,m in enumerate(fc['machines']):ax[1].plot(fd['time_s'],fpe[:,i]-fpe[0,i],label='G%d'%m['bus'])
    ax[1].set_ylabel('Electrical power drift (MW)');ax[1].set_xlabel('Time (s)');ax[1].legend(ncol=5,fontsize=8)
    save(fig,'01_flat_validation')
    fig,ax=plt.subplots(figsize=(10,5))
    for bus in pc['frequency_buses']:
        ax.plot(t,f0*(1+pd['BUS%d_df_pu'%bus]),linewidth=0.9,alpha=0.65,label='Bus %d'%bus)
    ax.plot(t,f,color='black',linewidth=1.8,label='COI (rotor speeds)')
    ax.axhline(f0,color='gray',linestyle=':');ax.axvline(event,color='red',linestyle='--',label='+60 MW at bus 20')
    ax.scatter(t[nadir_index],f[nadir_index],s=24,color='red',zorder=5)
    ax.set(xlabel='Time (s)',ylabel='Frequency (Hz)',title='IEEE39: primary frequency response (AGC off)')
    ax.legend();save(fig,'02_primary_frequency')
    fig,ax=plt.subplots(figsize=(10,5))
    for i,m in enumerate(pc['machines']):ax.plot(t,pe[:,i]-pe[before,i].mean(),label='G%d'%m['bus'])
    ax.axvline(event,color='gray',linestyle='--');ax.set(xlabel='Time (s)',ylabel='Electrical power change (MW)',title='Individual generator electrical responses')
    ax.legend(ncol=5);save(fig,'03_generator_power')
    fig,ax=plt.subplots(figsize=(10,5))
    ax.plot(t,pe.sum(axis=1)-pe[before].sum(axis=1).mean(),label='Total electrical generation')
    ax.plot(t,pm.sum(axis=1)-pm[before].sum(axis=1).mean(),label='Total mechanical input')
    ax.plot(t,load-load[before].mean(),label='Actual total active load')
    ax.axvline(event,color='gray',linestyle='--');ax.set(xlabel='Time (s)',ylabel='Change (MW)',title='Generation and load response: voltage-dependent loads')
    ax.legend();save(fig,'04_power_balance')
    with (OUT/'generator_response.csv').open('w',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['bus','mbase_mva','k1','delta_pmech_mw','delta_pelec_mw','governor_pmax_mw','final_pmech_mw'])
        for i,m in enumerate(pc['machines']):
            writer.writerow([m['bus'],m['mbase_mva'],m['governor']['k1'],dpm[i],dpe[i],m['governor']['pmax_pu']*m['mbase_mva'],pm[tail,i].mean()])
    print(json.dumps(metrics,indent=2))

if __name__=='__main__':main()
