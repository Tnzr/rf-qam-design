%% AI-based end-to-end RF system design: 16-QAM at 2.4 GHz
% MATLAB-compatible reference script for the report calculations.
% Requires basic MATLAB plus Signal Processing Toolbox for rcosdesign/pwelch.
clear; close all; clc;
rng(20241206);

fc = 2400e6;
Rb = 100e6;
k = 4;
Rs = Rb/k;
alpha = 0.35;
sps = 16;
fs = Rs*sps;

%% A3-A5: theoretical BER and required Eb/N0
qfun = @(x) 0.5*erfc(x/sqrt(2));
ber16 = @(g) 0.75*qfun(sqrt(0.8*g)) + ...
             0.50*qfun(3*sqrt(0.8*g)) - ...
             0.25*qfun(5*sqrt(0.8*g));
ebn0db = linspace(0,20,800);
ber = zeros(size(ebn0db));
for ii = 1:numel(ebn0db)
    ber(ii) = ber16(10^(ebn0db(ii)/10));
end
target = 1e-5;
idx = find(ber < target,1,'first');
ebn0reqdb = interp1(ber(idx-1:idx),ebn0db(idx-1:idx),target);
esn0reqdb = ebn0reqdb + 10*log10(k);
snroccreqdb = ebn0reqdb + 10*log10(k/(1+alpha));
fprintf('Required Eb/N0 = %.3f dB; Es/N0 = %.3f dB; occupied-BW SNR = %.3f dB\n',...
    ebn0reqdb,esn0reqdb,snroccreqdb);

figure; semilogy(ebn0db,ber,'LineWidth',1.8); grid on;
xlabel('E_b/N_0 (dB)'); ylabel('Bit error rate');
title('Gray-mapped 16-QAM theoretical BER'); ylim([1e-8 1]);

%% A6-A8: binary generation, Gray 16-QAM, RRC spectra
nsym = 8192;
bits = randi([0 1],nsym*k,1);
b = reshape(bits,4,[]).';
% Gray 4-PAM mapping: 00->-3, 01->-1, 11->+1, 10->+3
map4 = @(x) -3*(x(:,1)==0 & x(:,2)==0) -1*(x(:,1)==0 & x(:,2)==1) + ...
             1*(x(:,1)==1 & x(:,2)==1) +3*(x(:,1)==1 & x(:,2)==0);
I = map4(b(:,1:2)); Q = map4(b(:,3:4));
symbols = (I + 1j*Q)/sqrt(10);

figure; hold on; grid on;
for aa = [0.01 0.35 0.5 1.0]
    h = rcosdesign(aa,10,sps,'sqrt');
    h = h/sqrt(sum(h.^2));
    up = upsample(symbols,sps);
    x = conv(up,h,'same');
    x = x/sqrt(mean(abs(x).^2));
    [pxx,f] = pwelch(x,hamming(4096),2048,4096,fs,'centered');
    plot((fc+f)/1e6,10*log10(pxx*1e6),'LineWidth',1.2);
end
xlim([(fc-55e6)/1e6 (fc+55e6)/1e6]); ylim([-60 8]);
xlabel('RF frequency (MHz)'); ylabel('PSD (dBm/MHz, normalized)');
title('16-QAM spectra for RRC roll-off factors');
legend('\alpha=0.01','\alpha=0.35','\alpha=0.5','\alpha=1','Location','southwest');

%% B1: equivalent 90 dB path loss
pathlossdB = 90;
fprintf('Receive power for 0 dBm transmit channel power = %.1f dBm\n',-pathlossdB);

%% C: receiver cascade noise calculation
stageGaindB = [-2 19.4 -2 -6.8 -2 19.7];
stageNFdB   = [ 2 0.62  2  6.5  2  2.9];
Ftot = 10^(stageNFdB(1)/10);
Gtot = 10^(stageGaindB(1)/10);
for ii = 2:numel(stageGaindB)
    Ftot = Ftot + (10^(stageNFdB(ii)/10)-1)/Gtot;
    Gtot = Gtot*10^(stageGaindB(ii)/10);
end
fprintf('Cascade gain = %.2f dB; cascade NF = %.2f dB\n',...
    10*log10(Gtot),10*log10(Ftot));

% Thermal-noise feasibility at -90 dBm and 100 Mb/s
kb = 1.380649e-23; T = 290; Pr = 1e-3*10^(-90/10);
ebn0indB = 10*log10(Pr/(Rb*kb*T));
ebn0outdB = ebn0indB - 10*log10(Ftot);
fprintf('Input Eb/N0 = %.2f dB; output Eb/N0 = %.2f dB\n',ebn0indB,ebn0outdB);

%% C2/D: constellation target-AWGN example and EVM calculation
nplot = 2400;
ref = symbols(1:nplot).';
esn0 = k*10^(ebn0reqdb/10);
noise = sqrt((1/esn0)/2)*(randn(size(ref))+1j*randn(size(ref)));
rx = ref + noise;
evm = sqrt(mean(abs(rx-ref).^2)/mean(abs(ref).^2));
fprintf('Target-reference EVM = %.2f%% (%.2f dB)\n',100*evm,20*log10(evm));
figure; plot(real(rx),imag(rx),'.'); hold on; plot(real(ref),imag(ref),'wo');
axis equal; grid on; xlabel('I'); ylabel('Q');
title('16-QAM constellation at target operating point');

% D1: 0.5 dB transmit I/Q amplitude mismatch
ratio = 10^(0.5/20);
txamp = real(ref)*sqrt(ratio) + 1j*imag(ref)/sqrt(ratio);
rxamp = txamp + noise;
evmamp = sqrt(mean(abs(rxamp-ref).^2)/mean(abs(ref).^2));

% D2: 0.3 degree transmit I/Q phase mismatch
d = deg2rad(0.3);
txph = (real(ref)+imag(ref)*sin(d)) + 1j*(imag(ref)*cos(d));
rxph = txph + noise;
evmph = sqrt(mean(abs(rxph-ref).^2)/mean(abs(ref).^2));
fprintf('D1 EVM = %.2f%%; D2 EVM = %.2f%%\n',100*evmamp,100*evmph);
