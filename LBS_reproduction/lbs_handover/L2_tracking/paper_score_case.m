function score=paper_score_case(data,result,K)
%PAPER_SCORE_CASE Truth is available only to scoring, never to inference.
p=reshape(result.p,3,[]);[~,prediction]=max(p,[],1);
mask=data.evaluationMask(:).';active=mask & result.update(:).';
label=data.scenario.label;
score.finalProbabilities=result.blockP(:,end);
[~,score.finalPrediction]=max(score.finalProbabilities);
score.activeAccuracy=sum(prediction(active)==label)/max(1,sum(active));
score.activeCoverage=sum(active)/sum(mask);
error=reshape(result.x(3:4,:,:)-data.position,2,[]);
score.positionRMSE=sqrt(mean(sum(error(:,mask).^2,1)));
score.recognitionDelay=NaN;score.firstDecision=0;score.firstDecisionDelay=NaN;
last=0;count=0;times=data.t(:).';
for q=find(mask)
    if ~result.update(q),last=0;count=0;continue;end
    m=prediction(q);
    if m==last,count=count+1;else,last=m;count=1;end
    if count>=K
        if score.firstDecision==0
            score.firstDecision=m;score.firstDecisionDelay=times(q)-data.scenario.preTime;
        end
        if m==label && isnan(score.recognitionDelay)
            score.recognitionDelay=times(q)-data.scenario.preTime;
        end
    end
end
end
