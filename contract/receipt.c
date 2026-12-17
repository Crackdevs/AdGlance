/* AdGlance receipt type script, CKB-VM v2. Validates data and arithmetic only.
 * The issuer must be trusted. No script here transfers or authorizes funds.
 * Script args are exactly the 32-byte CKB data hash of this immutable receipt.
 * Constants from ckb-c-stdlib/ckb_consts.h. */
typedef unsigned long u64;
typedef unsigned char byte;
#define GROUP_OUT 0x0100000000000002UL
#define PRICE 100000000UL

static long load(long number, void *out, u64 *len, u64 index, u64 field) {
    register long a0 __asm__("a0") = (long)out;
    register long a1 __asm__("a1") = (long)len;
    register long a2 __asm__("a2") = 0;
    register long a3 __asm__("a3") = index;
    register long a4 __asm__("a4") = GROUP_OUT;
    register long a5 __asm__("a5") = field;
    register long a7 __asm__("a7") = number;
    __asm__ volatile("ecall" : "+r"(a0) : "r"(a1),"r"(a2),"r"(a3),"r"(a4),"r"(a5),"r"(a7) : "memory");
    return a0;
}

static u64 read64(const byte *p) {
    u64 n=0;
    for (int i=7;i>=0;--i) n=(n<<8)|p[i];
    return n;
}
static int record(const byte *data);
static int validate(void) {
#ifdef AG_BATCH
    byte data[88*500], hash[32], script[85];
#else
    byte data[88], hash[32], script[85];
#endif
    u64 len=sizeof(data);
    long result=load(2092,data,&len,0,0);
    if(result==1) return 0; /* allow destruction by the existing lock owner */
#ifdef AG_BATCH
    if(result!=0 || len==0 || len>sizeof(data) || len%88!=0) return 10;
    u64 count=len/88;
#else
    if(result!=0 || len!=sizeof(data)) return 10;
#endif
    len=sizeof(hash);
    if(load(2081,hash,&len,0,1)!=0 || len!=32) return 11;
    len=sizeof(script);
    if(load(2052,script,&len,0,0)!=0 || len!=85) return 12;
    /* Molecule Script header, code hash, hash type and Bytes length precede args. */
    for(int i=0;i<32;i++) if(script[53+i]!=hash[i]) return 13;
    len=sizeof(hash);
    if(load(2092,hash,&len,1,0)!=1) return 14;
#ifdef AG_BATCH
    /* Canonically sorted payment hashes make duplicate detection linear.
       The complete data set is bound to the script arguments above. */
    for(u64 i=0;i<count;i++) {
        const byte *row=data+i*88;
        if(i) {
            const byte *prev=row-88;
            int k=8;
            while(k<40 && prev[k]==row[k]) k++;
            if(k==40 || prev[k]>row[k]) return 19;
        }
        int code=record(row);
        if(code) return code;
    }
    return 0;
#else
    return record(data);
#endif
}
static int record(const byte *data) {
    if(data[0]!='M'||data[1]!='L'||data[2]!='R'||data[3]!='1'||data[7]!=1) return 15;
    byte nonzero=0;
    for(int i=8;i<40;i++) nonzero|=data[i];
    if(!nonzero || read64(data+40)!=PRICE || read64(data+48)!=0) return 16;
    int paid=data[4]==1 && data[5]==1 && data[6]==1;
    int closed=(data[4]==2 || data[4]==3) && data[5]==2 && (data[6]==2 || data[6]==3);
    if(!paid&&!closed) return 17;
    u64 from=read64(data+56), left=read64(data+64);
    u64 to=read64(data+72), right=read64(data+80);
    u64 delta=paid?PRICE:0;
    if(from<left || right<to || from-left!=delta || right-to!=delta) return 18;
    return 0;
}
__attribute__((noreturn)) void _start(void) {
    register long result __asm__("a0")=validate();
    register long exit_syscall __asm__("a7")=93;
    __asm__ volatile("ecall"::"r"(exit_syscall),"r"(result):"memory");
    __builtin_unreachable();
}
