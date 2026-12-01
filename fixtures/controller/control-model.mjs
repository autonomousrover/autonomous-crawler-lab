// Educational command model only. This module never connects to a vehicle.
export class Controller {
  constructor(){this.state='disarmed';this.stopClosed=true;this.seq=-1;this.lastRx=-Infinity;this.lastTick=null;this.syncAt=0;this.throttleUs=1500;this.input={steer:0,throttle:0,deadman:false};this.neutralEnabled=false;}
  expire(now){if((this.state==='armed'||this.state==='sync')&&now-this.lastRx>=250){this.state='timeout';this.throttleUs=1500;}}
  receive(p,now){
    this.expire(now);
    if(!Number.isSafeInteger(p.seq)||p.seq<=this.seq||!Number.isFinite(p.steer)||Math.abs(p.steer)>1||!Number.isFinite(p.throttle)||p.throttle<0||p.throttle>1||typeof p.deadman!=='boolean')return false;
    this.seq=p.seq;this.lastRx=now;this.input={steer:p.steer,throttle:p.throttle,deadman:p.deadman};return true;
  }
  arm(now){
    if(this.state==='armed'||this.state==='sync'||!this.stopClosed||now-this.lastRx>=250||this.input.throttle!==0||this.input.steer!==0||this.input.deadman)return false;
    this.state='sync';this.syncAt=now;this.lastTick=now;this.neutralEnabled=true;this.throttleUs=1500;return true;
  }
  setStop(closed){this.stopClosed=closed;this.throttleUs=1500;this.neutralEnabled=false;this.state=closed?'disarmed':'hardware-stop';}
  stop(){this.state=this.stopClosed?'stopped':'hardware-stop';this.throttleUs=1500;}
  tick(now){
    const dt=this.lastTick===null?0:Math.max(0,Math.min(50,now-this.lastTick));this.lastTick=now;
    if(!this.stopClosed)return;
    this.expire(now);
    if(this.state==='sync'){
      if(this.input.throttle!==0||this.input.steer!==0||this.input.deadman){this.state='stopped';this.throttleUs=1500;}
      else if(now-this.syncAt>=3000)this.state='armed';
    }
    if(this.state!=='armed'||!this.input.deadman){this.throttleUs=1500;return;}
    const target=1500+100*this.input.throttle;
    // Increase gently; reductions take effect immediately. Time is in milliseconds.
    this.throttleUs=target<=this.throttleUs?target:Math.min(target,this.throttleUs+100*dt/1000);
  }
  outputs(){
    const permit=this.stopClosed&&this.neutralEnabled;
    if(!permit)return {esc:null,servo:null,permit:false};
    const driving=this.state==='armed'&&this.input.deadman;
    return {esc:driving?Math.round(this.throttleUs):1500,servo:driving?Math.round(1500+100*this.input.steer):1500,permit:true};
  }
}
