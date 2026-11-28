import {Component,type ReactNode} from 'react';
import {UiButton} from './Primitives';

export default class ChunkBoundary extends Component<{children:ReactNode;onFallback:()=>void;message?:string;actionLabel?:string},{failed:boolean}>{
  state={failed:false};
  static getDerivedStateFromError(){return {failed:true};}
  render(){return this.state.failed?<p role="alert" className="ux-section-state">{this.props.message??'Map could not load.'} <UiButton onClick={this.props.onFallback}>{this.props.actionLabel??'Open the list'}</UiButton></p>:this.props.children;}
}
