import plistlib,uuid,base64,sys,subprocess
sid,src,out=sys.argv[1:4]
mp3=subprocess.run(['ffmpeg','-v','error','-i',src,'-c:a','libmp3lame','-b:a','64k','-map_metadata','-1','-write_xing','0','-f','mp3','-'],capture_output=True,check=True).stdout
U=lambda n:str(uuid.uuid5(uuid.NAMESPACE_URL,'shabbat-alarm/'+n)).upper()
att=lambda n,name:{'Value':{'OutputUUID':U(n),'OutputName':name,'Type':'ActionOutput'},'WFSerializationType':'WFTextTokenAttachment'}
A=lambda i,**p:{'WFWorkflowActionIdentifier':'is.workflow.actions.'+i,'WFWorkflowActionParameters':p}
g=U('if')
acts=[
 A('getipaddress',WFIPAddressSourceOption='External',WFIPAddressTypeOption='IPv4',UUID=U('ip')),
 A('conditional',GroupingIdentifier=g,WFControlFlowMode=0,WFCondition=101,WFInput={'Type':'Variable','Variable':att('ip','Current IP Address')}),
 A('setvolume',WFVolume=1.0),
 A('gettext',WFTextActionText=base64.b64encode(mp3).decode(),UUID=U('txt')),
 A('base64encode',WFEncodeMode='Decode',WFInput=att('txt','Text'),UUID=U('dec')),
 A('setitemname',WFInput=att('dec','Base64 Encoded'),WFName='alarm.mp3',WFDontIncludeFileExtension=False,UUID=U('name')),
 A('playsound',WFInput=att('name','Renamed Item')),
 A('conditional',GroupingIdentifier=g,WFControlFlowMode=2,UUID=U('end'))]
w={'WFWorkflowClientVersion':'2607.0.2','WFWorkflowMinimumClientVersion':900,'WFWorkflowMinimumClientVersionString':'900','WFWorkflowHasOutputFallback':False,'WFWorkflowHasShortcutInputVariables':False,
 'WFWorkflowIcon':{'WFWorkflowIconStartColor':463140863,'WFWorkflowIconGlyphNumber':59403},'WFWorkflowImportQuestions':[],'WFWorkflowInputContentItemClasses':[],'WFWorkflowOutputContentItemClasses':[],'WFWorkflowTypes':[],'WFQuickActionSurfaces':[],'WFWorkflowActions':acts}
open(out,'wb').write(plistlib.dumps(w)); print(sid,len(mp3),'mp3',len(open(out,'rb').read()),'plist')
