// The laws of the game: whole matches are played without a picture, and nobody may break one.
//   g++ -std=c++20 -O2 -Icore/src tools/laws.cpp -o /tmp/laws && /tmp/laws data/motion.bin 20
#include <bits/stdc++.h>
#define private public
#include "match.h"
#undef private
#include <fstream>
using namespace pm;
int main(int n,char**v){ std::ifstream f(v[1],std::ios::binary); std::vector<char> b((std::istreambuf_iterator<char>(f)),{}); Moves D; D.load(reinterpret_cast<const uint8_t*>(b.data()),b.size());
 int G=atoi(v[2]); std::map<std::string,int> C; std::vector<double> hold; int show=10,so=8,sd=8,sn=10; double worst=0,feetIn=99; int let=0,passes=0;
 const char*W[]={"kick-off","throw-in","goal kick","free kick","free kick (offside)","corner","after a goal"};
 for(int g=0;g<G;g++){ Match m(D,uint32_t(500+g)); m.open=true;m.live_list=true;m.rate=.26;m.goalsIn90[0]=m.goalsIn90[1]=1.335;m.setup("4-3-3","4-4-2");
  double T=0,h0=-1,outq=0; bool in=false,oe=false,pl=false; Man*kicker=nullptr,*rest=nullptr; double kT=-1; std::set<Man*> offs; Man*to=nullptr; double pT=-1,near_=99,slow=9; bool counted=false; double rx=0,rz=0,rv=0,lx_=0,lz_=0,outX=0; bool wasOut=true; int calls=0; bool hadCall=false;
  while(!m.done&&T<1500){ auto prev=m.B.st; Man*by=m.B.by,*bp=m.B.p; int why=m.B.why; double byT=m.B.byT; m.step(1/60.);T+=1/60.; auto&B=m.B;
   if(B.st==HAND&&B.p&&!B.p->i&&(m.playing||m.what!=1)){ double a=m.A(B.p->s),dx=52.5+B.x*a,over=std::max(dx-16.5,std::fabs(B.z)-20.16);
     if(!in){in=true;h0=T;oe=false;C["taken in the hands"]++; if(by&&by->s==B.p->s&&by!=B.p&&why==W_PASS)C["LAW: back-pass by hand"]++;}
     worst=std::max(worst,over); if(over>.0&&!oe){oe=true;C["LAW: held outside the box"]++; if(show-->0)printf("g%d %.1f' held %.1f m out after %.1f s playing %d\n",g,m.clock,over,T-h0,m.playing);} }
   else if(in){in=false;hold.push_back(T-h0);if(T-h0>8)C["LAW: held over 8 s"]++;}
   if(m.playing&&!m.call&&(std::fabs(B.z)>34.35||(std::fabs(B.x)>52.85&&std::fabs(B.z)>3.8))&&B.st!=HAND&&m.time>.1){ outq+=1/60.; if(outq>.5){outq=-99;C["LAW: play goes on with the ball out"]++; if(so-->0)printf("out: x %.1f z %.1f y %.1f st %d why %d busyShot %d\n",B.x,B.z,B.y,B.st,B.why,m.busyShot);} } else outq=0;
   // a pass comes close to the man it is meant for, and he stands there and lets it go by: now and then a bad touch, never a habit
   if(B.st==FREE&&B.to&&B.why==W_PASS&&m.playing){ if(B.byT!=pT){pT=B.byT;to=B.to;near_=99;counted=false;passes++;} if(B.y<1&&to==B.to){ double d=std::hypot(B.x-to->M.x,B.z-to->M.z); if(d<near_){near_=d;slow=std::hypot(to->M.vx,to->M.vz);} if(!counted&&near_<1.6&&d>near_+1.5&&slow<1.5&&!to->M.act){counted=true;let++;} } }
   int ty=m.call?-1:m.what;
   if(m.playing&&!pl){ Man*k=B.by&&B.st==FREE?B.by:B.p?B.p:B.by; int w=std::clamp(m.what,0,6); std::string nm=W[w]; C["restart: "+nm]++;
     if(k){ rest=k; double near=99; int inbox=0,half=0; double a=m.A(k->s); Man*nn=nullptr; for(Man*q:m.men[1-k->s]){ double d=std::hypot(q->M.x-B.x,q->M.z-B.z); if(q->i&&d<near){near=d;nn=q;} if(q->i&&52.5+q->M.x*a<16.5&&std::fabs(q->M.z)<20.1)inbox++; } for(int s=0;s<2;s++)for(Man*q:m.men[s])if(q!=k&&q->M.x*m.A(s)>.6)half++;
      if((w==3||w==4||w==5||w==0||w==6)&&near<8.9){C["LAW: opponent too near, "+nm]++; if(sn-->0)printf("near %s %.1f m at x %.1f z %.1f\n",nm.c_str(),near,B.x,B.z);} if(w==1&&near<2){printf("throw-in g%d %.1f' nearest %.2f m at x %.1f z %.1f, act %s job %d run %d v %.1f laid %d own %d s %d\n",g,m.clock,near,nn->M.x,nn->M.z,nn->M.act?nn->M.act->e->k.c_str():"-",(int)(bool)nn->job,(int)nn->M.run,std::hypot(nn->M.vx,nn->M.vz),(int)m.laid,m.own,k->s);C["LAW: opponent within 2 m, throw-in"]++;}
      if(w==2&&inbox)C["LAW: opponent in the box, goal kick"]++; if((w==0||w==6)&&half)C["LAW: in the other half, "+nm]++; if(w==1){ // both feet on the ground behind the line, the ball from over the head, there where it went out
       float*F=k->M.foot; double zz=std::min(std::fabs(F[2]),std::fabs(F[5])); feetIn=std::min(feetIn,zz); if(zz<34.0||zz>36){C["LAW: throw-in with a foot in the pitch"]++;} if(std::max(F[1],F[4])>.24)C["LAW: throw-in with a foot in the air"]++; if(B.y<1.5)C["LAW: throw-in not from over the head"]++; if(!wasOut)C["LAW: throw-in, but the ball had not been out"]++; if(std::fabs(k->M.x-outX)>1.6)C["LAW: throw-in from another place"]++; }
      if(w==5&&std::hypot(52.5-std::fabs(rx),34-std::fabs(rz))>1.1)C["LAW: corner not from the arc"]++; if(w==2&&(52.5-std::fabs(rx)>5.62||std::fabs(rz)>9.28))C["LAW: goal kick from outside the goal area"]++; if((w==0||w==6)&&std::hypot(rx,rz)>.3)C["LAW: kick-off not from the spot"]++; if(w!=1&&rv>.3)C["LAW: the ball was still rolling, "+nm]++; } }
   if(!m.playing){ if(B.st!=FREE){rx=B.x;rz=B.z;rv=std::hypot(B.x-lx_,B.z-lz_)*60;} } lx_=B.x;lz_=B.z; if(m.call&&!hadCall){ wasOut=m.call->k!=C_THROWIN||std::fabs(B.z)>34.1; outX=std::clamp(B.x,-51.,51.); }
   pl=m.playing;
   if(rest&&B.p&&prev==FREE){ if(B.p==rest&&(B.by==rest)){C["LAW: taker touches it twice"]++;} rest=nullptr; } else if(rest&&B.by&&B.by!=rest)rest=nullptr;
   if(B.st==FREE&&B.by&&B.byT!=byT){ offs.clear(); kicker=B.by; bool exempt=(rest==kicker&&(m.what==1||m.what==2||m.what==5)); if(!exempt){int s=kicker->s; double a=m.A(s),line=m.offLine(s)-52.5; for(Man*q:m.men[s])if(q!=kicker&&q->M.x*a>line+.35)offs.insert(q);} }
   if(prev==FREE&&B.p&&kicker&&B.st!=FREE&&m.playing){ if(B.p->s==kicker->s&&offs.count(B.p)){C["he was offside and got it"]++; if(!(m.flag&&m.flag->q==B.p)&&!m.call){C["LAW: offside not given"]++; if(sd-->0)printf("offside g%d %.1f' why %d y %.1f taker role %d early %d what %d\n",g,m.clock,why,B.y,B.p->role,(int)(B.p->run&&B.p->run->early),m.what);} } kicker=nullptr;offs.clear(); }
   if(m.call&&!hadCall)C[std::string("called ")+std::to_string((int)m.call->k)]++; hadCall=(bool)m.call;
   for(int s=0;s<2;s++)if(m.men[s].size()>11)C["LAW: more than eleven"]++; } }
 for(auto&[k,x]:C)printf("  %-40s %5d  %.2f a match\n",k.c_str(),x,double(x)/G); std::sort(hold.begin(),hold.end()); if(hold.size())printf("held: half %.1f s, most %.1f; farthest out %.1f m\n",hold[hold.size()/2],hold.back(),worst);
 int bad=0; for(auto&[k,x]:C)if(k.rfind("LAW:",0)==0)bad+=x; printf("throw-ins: the foot nearest to the pitch was %.2f m behind the line\n",feetIn-34); printf("%d of %d passes went by a man who stood there\n",let,passes); if(let>G*.4+2){bad++;printf("LAW: too many passes are let go by\n");} printf("%d broken laws in %d matches\n",bad,G); return bad?1:0; }
